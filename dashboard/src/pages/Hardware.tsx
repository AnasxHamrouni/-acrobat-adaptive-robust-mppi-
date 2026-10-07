import { BulletList, Section, UncertaintyBadge } from "../components/ui";
import {
  communication,
  compute,
  controller,
  delay,
  mechanism,
  model,
  parameterWarning,
  power,
  sensing,
  stateNames,
  task,
  uncertainParameters,
} from "../data/project";

export function HardwarePage() {
  return (
    <div className="page">
      <div className="page-intro">
        <p className="kicker">Hardware and constraints · September 2026</p>
        <h1>The rig that the claim has to fit.</h1>
        <p>
          These are stated project conditions, not identified parameters. The 55 ms figure
          is an unmounted position-mode observation. It is unconfirmed as the mounted
          torque-mode delay.
        </p>
      </div>

      <div className="split">
        <Section title="Mechanism">
          <dl className="kv">
            <dt>Type</dt>
            <dd>{mechanism.type}</dd>
            <dt>Passive joint</dt>
            <dd>{mechanism.passiveJoint}</dd>
            <dt>Actuated joint</dt>
            <dd>{mechanism.actuatedJoint}</dd>
            <dt>Actuator</dt>
            <dd>{mechanism.actuator}</dd>
            <dt>Transmission</dt>
            <dd>{mechanism.transmission}</dd>
            <dt>Shoulder to elbow</dt>
            <dd>{mechanism.shoulderToElbowM} m</dd>
            <dt>Elbow to end</dt>
            <dd>{mechanism.elbowToEndM} m</dd>
          </dl>
        </Section>
        <Section title="Task">
          <dl className="kv">
            <dt>Hanging state</dt>
            <dd>{task.hangingState}</dd>
            <dt>Upright target</dt>
            <dd>{task.uprightTarget}</dd>
            <dt>Estimated energy difference</dt>
            <dd>{task.estimatedEnergyDifferenceJ} J</dd>
            <dt>State</dt>
            <dd>{stateNames.join(", ")}</dd>
          </dl>
        </Section>
      </div>

      <div className="callout red">
        <h2>Supply limit</h2>
        <p>
          {power.supplyVoltageV} V supply, {power.supplyCurrentLimitA} A current limit,
          planning torque clipped at {power.planningTorqueClipNm} N·m. {power.note}
        </p>
      </div>

      <div className="split">
        <Section title="Communication">
          <dl className="kv">
            <dt>Bus</dt>
            <dd>{communication.bus}</dd>
            <dt>Bitrate</dt>
            <dd>{communication.bitrateMbps} Mbit/s</dd>
          </dl>
        </Section>
        <Section title="Compute">
          <dl className="kv">
            <dt>Target</dt>
            <dd>{compute.target}</dd>
            <dt>GPU</dt>
            <dd>
              {compute.gpuArchitecture}, {compute.fp32CudaCores} FP32 CUDA cores, JetPack{" "}
              {compute.jetpack}
            </dd>
            <dt>Control deadline</dt>
            <dd>{compute.deadlineMs} ms</dd>
            <dt>GPU kernel</dt>
            <dd>
              Stated project status, September 2026: {compute.gpuKernelStatus}. Do not report
              timings from a kernel that does not exist.
            </dd>
          </dl>
        </Section>
      </div>

      <Section title="Current controller">
        <dl className="kv">
          <dt>Type</dt>
          <dd>{controller.type}</dd>
          <dt>Sequences</dt>
          <dd>{controller.sequences}</dd>
          <dt>Horizon</dt>
          <dd>
            {controller.horizonSteps} steps, {controller.horizonSeconds} s, control step{" "}
            {controller.controlStepMs} ms
          </dd>
          <dt>Temperature and exploration</dt>
          <dd>
            λ = {controller.lambda}, σ = {controller.explorationSigmaNm} N·m
          </dd>
          <dt>Tasks</dt>
          <dd>{controller.tasks.join(", ")}</dd>
          <dt>Known cost problem</dt>
          <dd>{controller.knownCostProblem}</dd>
          <dt>Robust ensemble</dt>
          <dd>{controller.robustEnsemble ? "Yes" : "No"}</dd>
          <dt>Parameter adaptation</dt>
          <dd>{controller.parameterAdaptation ? "Yes" : "No"}</dd>
        </dl>
      </Section>

      <section className="panel danger-panel">
        <div className="panel-head">
          <h2>Delay measurement that must not be over-claimed</h2>
        </div>
        <p>
          Mean {delay.meanMs} ms, observed worst {delay.observedWorstMs} ms, n ={" "}
          {delay.sampleCount}. Mode: {delay.measurementMode}. Encoder: {delay.encoder}. The
          current FIFO is {delay.fifoSubsteps} substeps of {delay.fifoSubstepMs} ms, about{" "}
          {delay.fifoApproximateMs} ms.
        </p>
        <p>
          <UncertaintyBadge label="Unconfirmed" /> for mounted torque mode. The number is a
          real observation of a different condition.
        </p>
        <BulletList items={delay.validity} />
      </section>

      <Section title="Planner model">
        <dl className="kv">
          <dt>Planner</dt>
          <dd>{model.planner}</dd>
          <dt>Integration</dt>
          <dd>
            {model.integration}, {model.substepMs} ms substep
          </dd>
          <dt>Evaluation</dt>
          <dd>{model.evaluation.join("; ")}</dd>
          <dt>MuJoCo differences already named</dt>
          <dd>{model.mujocoDifferences.join("; ")}</dd>
          <dt>Sampling boundary</dt>
          <dd>{model.samplingNote}</dd>
        </dl>
      </Section>

      <Section title="Uncertain parameters">
        <p className="callout amber">{parameterWarning}</p>
        <div className="table-wrap chart-table">
          <table>
            <thead>
              <tr>
                <th>Parameter</th>
                <th>Low</th>
                <th>High</th>
                <th>Unit</th>
                <th>Status of the interval</th>
              </tr>
            </thead>
            <tbody>
              {uncertainParameters.map((parameter) => (
                <tr key={parameter.name}>
                  <td>{parameter.name}</td>
                  <td className="num">{parameter.low}</td>
                  <td className="num">{parameter.high}</td>
                  <td>{parameter.unit}</td>
                  <td>Planning range, not a confidence interval</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="Sensing">
        <dl className="kv">
          <dt>External encoders</dt>
          <dd>{sensing.externalEncoders}</dd>
          <dt>Status</dt>
          <dd>
            Stated project status, September 2026: {sensing.status}. Not yet a finished
            measurement chain.
          </dd>
          <dt>In the control loop</dt>
          <dd>{sensing.inControlLoop ? "Yes" : "No"}</dd>
          <dt>Velocity source today</dt>
          <dd>{sensing.velocitySource}</dd>
        </dl>
      </Section>
    </div>
  );
}
