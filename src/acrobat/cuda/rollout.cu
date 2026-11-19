// Fused MPPI rollout for the Jetson Xavier NX (Volta, sm_72, 384 CUDA cores, 6 SMs).
//
// One thread integrates one sample for the whole horizon. The next state depends
// on the current one, so the time axis stays inside the thread. A launch per
// substep would spend the 20 ms budget on launch overhead.
//
// The step matches AcrobatDynamics.step_semi_implicit with command=True:
// apply_input, then M qdd + C qd + G + F = B u, semi-implicit Euler.
// Costs match mppi_cost.py, including stage_scale on the summed stage cost.
// Arithmetic is FP32, the fast path on this GPU.
// Parameter order is acrobat.gpu_rollout.PARAM_NAMES.

#include <cuda_runtime.h>
#include <math.h>
#include <stdio.h>

enum {
    P_M1 = 0,
    P_M2,
    P_L1,
    P_LC1,
    P_LC2,
    P_IZZ1,
    P_IZZ2,
    P_G,
    P_B1,
    P_B2,
    P_FC1,
    P_FC2,
    P_EPS,
    P_TAU_MAX,
    P_GAIN,
    P_BELT,
    P_BACKLASH,
    P_ROTOR,
    P_MOTOR_B,
    P_MOTOR_FC,
    P_FS2,
    P_FSM,
    P_VS,
    P_TS_N,
    P_TS_SPEED0,
    P_TS_SPEED9 = P_TS_SPEED0 + 9,
    P_TS_TORQUE0,
    P_TS_TORQUE9 = P_TS_TORQUE0 + 9,
    P_IN0,
    P_IN1,
    P_C0,
    P_C1,
    P_TASK,
    P_Q2_DES,
    P_W_Q1,
    P_W_Q2,
    P_W_QD,
    P_W_U,
    P_W_TERM,
    P_W_HANG,
    P_W_ENERGY,
    P_E_MAX,
    P_E_HANG,
    P_W_QD_HOLD,
    P_W_OVER,
    P_E_UP,
    P_W_TERM_ENERGY,
    P_STAGE_SCALE,
    P_COUNT
};

static __constant__ float c_p[P_COUNT];

static float* d_u = nullptr;
static float* d_cost = nullptr;
static int cap_u = 0;
static int cap_cost = 0;

static void set_err(char* err, int errlen, const char* msg) {
    if (err != nullptr && errlen > 0) {
        snprintf(err, static_cast<size_t>(errlen), "%s", msg);
    }
}

static int ensure_buffers(int n, int steps, char* err, int errlen) {
    int need_u = n * steps;
    if (need_u > cap_u) {
        if (d_u != nullptr) {
            cudaFree(d_u);
            d_u = nullptr;
            cap_u = 0;
        }
        cudaError_t st = cudaMalloc(&d_u, static_cast<size_t>(need_u) * sizeof(float));
        if (st != cudaSuccess) {
            set_err(err, errlen, cudaGetErrorString(st));
            return -1;
        }
        cap_u = need_u;
    }
    if (n > cap_cost) {
        if (d_cost != nullptr) {
            cudaFree(d_cost);
            d_cost = nullptr;
            cap_cost = 0;
        }
        cudaError_t st = cudaMalloc(&d_cost, static_cast<size_t>(n) * sizeof(float));
        if (st != cudaSuccess) {
            set_err(err, errlen, cudaGetErrorString(st));
            return -1;
        }
        cap_cost = n;
    }
    return 0;
}

__device__ float wrap_pi(float angle) {
    return atan2f(sinf(angle), cosf(angle));
}

__device__ void mass_matrix(float q2, float& m11, float& m12, float& m22) {
    float c2 = cosf(q2);
    float n = c_p[P_BELT];
    float J = c_p[P_ROTOR];
    float lc1 = c_p[P_LC1];
    float lc2 = c_p[P_LC2];
    float l1 = c_p[P_L1];
    m11 = c_p[P_IZZ1] + c_p[P_IZZ2] + c_p[P_M1] * lc1 * lc1
        + c_p[P_M2] * (l1 * l1 + lc2 * lc2 + 2.f * l1 * lc2 * c2) + J;
    m12 = c_p[P_IZZ2] + c_p[P_M2] * (lc2 * lc2 + l1 * lc2 * c2) + J * n;
    m22 = c_p[P_IZZ2] + c_p[P_M2] * lc2 * lc2 + J * n * n;
}

__device__ float energy_of(float q1, float q2, float dq1, float dq2, float m11, float m12, float m22) {
    float q12 = q1 + q2;
    float kinetic = 0.5f * (dq1 * (m11 * dq1 + m12 * dq2) + dq2 * (m12 * dq1 + m22 * dq2));
    float potential = -c_p[P_G] * (
        c_p[P_M1] * c_p[P_LC1] * cosf(q1)
        + c_p[P_M2] * (c_p[P_L1] * cosf(q1) + c_p[P_LC2] * cosf(q12)));
    return kinetic + potential;
}

__device__ float stage_cost(float q1, float q2, float dq1, float dq2, float u) {
    int task = static_cast<int>(c_p[P_TASK] + 0.5f);
    float raw2 = dq1 * dq1 + dq2 * dq2;
    if (task == 0) {
        float e1 = wrap_pi(q1);
        float e2 = wrap_pi(q2 - c_p[P_Q2_DES]);
        return c_p[P_W_Q1] * e1 * e1 + c_p[P_W_Q2] * e2 * e2 + c_p[P_W_QD] * raw2 + c_p[P_W_U] * u * u;
    }
    float spd2 = fminf(fmaxf(raw2, 0.f), 80.f);
    float m11, m12, m22;
    mass_matrix(q2, m11, m12, m22);
    float energy = energy_of(q1, q2, dq1, dq2, m11, m12, m22);
    if (task == 1) {
        float pumped = fminf(fmaxf(energy - c_p[P_E_HANG], 0.f), c_p[P_E_MAX]);
        float hang = 1.f + cosf(q1);
        return c_p[P_W_HANG] * hang - c_p[P_W_ENERGY] * pumped + c_p[P_W_QD] * spd2 + c_p[P_W_U] * u * u;
    }
    float below = fminf(fmaxf(c_p[P_E_UP] - energy, 0.f), 20.f);
    float above = fminf(fmaxf(energy - c_p[P_E_UP], 0.f), 20.f);
    const float pi = 3.14159265358979323846f;
    float e1 = wrap_pi(q1 - pi);
    float e2 = wrap_pi(q2);
    float near = 0.5f * (1.f - cosf(q1));
    return c_p[P_W_Q1] * e1 * e1 + c_p[P_W_Q2] * near * e2 * e2 + c_p[P_W_ENERGY] * below
        + c_p[P_W_OVER] * above + (c_p[P_W_QD] + c_p[P_W_QD_HOLD] * near) * spd2 + c_p[P_W_U] * u * u;
}

__device__ float terminal_cost(float q1, float q2, float dq1, float dq2) {
    int task = static_cast<int>(c_p[P_TASK] + 0.5f);
    if (task == 0) {
        float e1 = wrap_pi(q1);
        float e2 = wrap_pi(q2 - c_p[P_Q2_DES]);
        return c_p[P_W_TERM] * (e1 * e1 + e2 * e2);
    }
    if (task == 1) {
        float m11, m12, m22;
        mass_matrix(q2, m11, m12, m22);
        float energy = energy_of(q1, q2, dq1, dq2, m11, m12, m22);
        float pumped = fminf(fmaxf(energy - c_p[P_E_HANG], 0.f), c_p[P_E_MAX]);
        float hang = 1.f + cosf(q1);
        return c_p[P_W_TERM] * hang - c_p[P_W_TERM_ENERGY] * pumped;
    }
    const float pi = 3.14159265358979323846f;
    float e1 = wrap_pi(q1 - pi);
    float e2 = wrap_pi(q2);
    float spd2 = fminf(fmaxf(dq1 * dq1 + dq2 * dq2, 0.f), 80.f);
    return c_p[P_W_TERM] * (e1 * e1 + e2 * e2 + 0.4f * spd2);
}

__device__ bool exploded(float q1, float q2, float dq1, float dq2) {
    return !isfinite(q1) || !isfinite(q2) || !isfinite(dq1) || !isfinite(dq2)
        || (dq1 * dq1 + dq2 * dq2) > 6400.f;
}

// Largest torque along |motor_speed| from the measured table (linear, 0 past the last point).
__device__ float torque_limit_along(float w) {
    int n = static_cast<int>(c_p[P_TS_N]);
    float a = fabsf(w);
    if (a <= c_p[P_TS_SPEED0]) {
        return c_p[P_TS_TORQUE0];
    }
    for (int i = 1; i < n; ++i) {
        float s0 = c_p[P_TS_SPEED0 + i - 1];
        float s1 = c_p[P_TS_SPEED0 + i];
        if (a <= s1) {
            float f = (a - s0) / (s1 - s0);
            return c_p[P_TS_TORQUE0 + i - 1] + f * (c_p[P_TS_TORQUE0 + i] - c_p[P_TS_TORQUE0 + i - 1]);
        }
    }
    return 0.f;
}

// motor_speed: motor-shaft speed c·qd. Torque-speed limit as AcrobatDynamics.apply_input.
__device__ float apply_input(float u, float motor_speed) {
    float scale = c_p[P_GAIN] * c_p[P_BELT];
    float applied = scale * u;
    float backlash = c_p[P_BACKLASH];
    if (backlash > 0.f) {
        float thresh = 0.05f * c_p[P_TAU_MAX] * (backlash / 0.02f);
        if (fabsf(applied) < thresh) {
            applied = 0.f;
        }
    }
    if (c_p[P_TS_N] >= 2.f) {
        float lim = scale * torque_limit_along(motor_speed);
        if (motor_speed >= 0.f) {
            applied = fminf(applied, lim);
        }
        if (motor_speed <= 0.f) {
            applied = fmaxf(applied, -lim);
        }
    }
    return fminf(fmaxf(applied, -c_p[P_TAU_MAX]), c_p[P_TAU_MAX]);
}

// Velocity-strengthening term f_s·exp(-(v/v_s)^2)·tanh(v/eps), as AcrobatDynamics.stribeck.
__device__ float stribeck(float v, float fs, float eps) {
    if (fs == 0.f) {
        return 0.f;
    }
    float r = v / c_p[P_VS];
    return fs * expf(-r * r) * tanhf(v / eps);
}

__global__ void rollout_cost(float4 x0, const float* __restrict__ controls, float* costs, int n, int steps, float dt) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) {
        return;
    }
    float q1 = x0.x;
    float q2 = x0.y;
    float dq1 = x0.z;
    float dq2 = x0.w;
    if (exploded(q1, q2, dq1, dq2)) {
        costs[i] = HUGE_VALF;
        return;
    }
    const float* u_row = controls + static_cast<long long>(i) * steps;
    float sum = 0.f;
    float eps = fmaxf(c_p[P_EPS], 1e-9f);
    for (int t = 0; t < steps; ++t) {
        float u = u_row[t];
        float speed = c_p[P_C0] * dq1 + c_p[P_C1] * dq2;
        float applied = apply_input(u, speed);
        float m11, m12, m22;
        mass_matrix(q2, m11, m12, m22);
        float s2 = sinf(q2);
        float h = -c_p[P_M2] * c_p[P_L1] * c_p[P_LC2] * s2;
        float cor1 = h * (2.f * dq1 * dq2 + dq2 * dq2);
        float cor2 = -h * dq1 * dq1;
        float q12 = q1 + q2;
        float g1 = c_p[P_G] * (
            c_p[P_M1] * c_p[P_LC1] * sinf(q1)
            + c_p[P_M2] * (c_p[P_L1] * sinf(q1) + c_p[P_LC2] * sinf(q12)));
        float g2 = c_p[P_G] * c_p[P_M2] * c_p[P_LC2] * sinf(q12);
        float f1 = c_p[P_B1] * dq1 + c_p[P_FC1] * tanhf(dq1 / eps);
        float f2 = c_p[P_B2] * dq2 + c_p[P_FC2] * tanhf(dq2 / eps) + stribeck(dq2, c_p[P_FS2], eps);
        float drag = c_p[P_MOTOR_B] * speed + c_p[P_MOTOR_FC] * tanhf(speed / eps) + stribeck(speed, c_p[P_FSM], eps);
        f1 += drag * c_p[P_C0];
        f2 += drag * c_p[P_C1];
        float rhs1 = -cor1 - g1 - f1 + applied * c_p[P_IN0];
        float rhs2 = -cor2 - g2 - f2 + applied * c_p[P_IN1];
        float det = m11 * m22 - m12 * m12;
        if (!isfinite(det) || fabsf(det) < 1e-12f) {
            costs[i] = HUGE_VALF;
            return;
        }
        float qdd1 = (m22 * rhs1 - m12 * rhs2) / det;
        float qdd2 = (m11 * rhs2 - m12 * rhs1) / det;
        dq1 += dt * qdd1;
        dq2 += dt * qdd2;
        q1 += dt * dq1;
        q2 += dt * dq2;
        if (exploded(q1, q2, dq1, dq2)) {
            costs[i] = HUGE_VALF;
            return;
        }
        sum += stage_cost(q1, q2, dq1, dq2, u);
    }
    costs[i] = c_p[P_STAGE_SCALE] * sum + terminal_cost(q1, q2, dq1, dq2);
}

extern "C" int acrobat_cuda_device_name(char* buf, int buflen) {
    if (buf == nullptr || buflen < 2) {
        return -1;
    }
    cudaDeviceProp prop;
    cudaError_t st = cudaGetDeviceProperties(&prop, 0);
    if (st != cudaSuccess) {
        snprintf(buf, static_cast<size_t>(buflen), "unavailable");
        return -1;
    }
    snprintf(buf, static_cast<size_t>(buflen), "%s", prop.name);
    return 0;
}

extern "C" int acrobat_cuda_rollout_costs(
    const float* x0,
    const float* controls,
    float* costs,
    int n,
    int steps,
    float dt,
    const float* params,
    char* err,
    int errlen) {
    if (n < 0 || steps < 0 || x0 == nullptr || params == nullptr || (n > 0 && steps > 0 && controls == nullptr)) {
        set_err(err, errlen, "bad rollout arguments");
        return -1;
    }
    if (n == 0 || steps == 0) {
        return 0;
    }
    cudaError_t st = cudaMemcpyToSymbol(c_p, params, sizeof(c_p));
    if (st != cudaSuccess) {
        set_err(err, errlen, cudaGetErrorString(st));
        return -1;
    }
    if (ensure_buffers(n, steps, err, errlen) != 0) {
        return -1;
    }
    size_t bytes = static_cast<size_t>(n) * static_cast<size_t>(steps) * sizeof(float);
    st = cudaMemcpy(d_u, controls, bytes, cudaMemcpyHostToDevice);
    if (st != cudaSuccess) {
        set_err(err, errlen, cudaGetErrorString(st));
        return -1;
    }
    int threads = 128;
    int blocks = (n + threads - 1) / threads;
    float4 x = make_float4(x0[0], x0[1], x0[2], x0[3]);
    rollout_cost<<<blocks, threads>>>(x, d_u, d_cost, n, steps, dt);
    st = cudaGetLastError();
    if (st != cudaSuccess) {
        set_err(err, errlen, cudaGetErrorString(st));
        return -1;
    }
    st = cudaDeviceSynchronize();
    if (st != cudaSuccess) {
        set_err(err, errlen, cudaGetErrorString(st));
        return -1;
    }
    st = cudaMemcpy(costs, d_cost, static_cast<size_t>(n) * sizeof(float), cudaMemcpyDeviceToHost);
    if (st != cudaSuccess) {
        set_err(err, errlen, cudaGetErrorString(st));
        return -1;
    }
    return 0;
}
