# Diagram template: one method vs nominal MPPI

**Applies to every pairwise figure from now on** (L1, DA, LLA, Vahs, …).

Use **one figure per paper**. Do not pack the whole taxonomy into a single image.

Suggested order:
1. L1-MPPI  
2. DA-MPPI  
3. LLA-MPPI  
4. Vahs PRMPPI  
5. Gandhi RMPPI  
6. Shield / CVaR  
7. VIMPPI (optional)

---

## Permanent design rules (do not violate)

### Visual language
- Landscape 16:9, high-fidelity academic illustration (same polish as `compare_l1_vs_nominal.jpg`).
- Soft paper background, rounded cards, soft shadows.
- **Never** matplotlib flat schematics for thesis figures.
- **Never** sticky-note overlays on an unmodified Williams cartoon.

### Color template (series-wide — no gold)

| Role | Color | Hex |
|------|-------|-----|
| Nominal MPPI (left column, always) | Teal | `#0F766E` / fill `#CCFBF1` |
| Unchanged stages on right | Muted gray-teal | `#E5E7EB` / edge `#9CA3AF` |
| Paper contribution / changed / inserted | **Purple** | `#7C3AED` / fill `#EDE9FE` |
| Background | Soft paper | `#F3F4F6` |

**Do not use gold/yellow.** Purple is the single accent for “what this paper adds,” matching the L1 figure so the series reads as one set. (Older DA green accent may be left as-is or regenerated later to purple for full series consistency.)

### Math-first, minimal text
- Prefer **equations and symbols** over phrases or paragraphs.
- Per card: short stage name **or** equation — not both as prose. Ideal: number + symbol/equation only.
- **Forbidden:** novelty callout bubbles, multi-line explanations, “caption: …”, footer essays, hardware marketing lines unless ≤6 words.
- Bottom strip: **3 chips**, each ≤1 short label + 1 equation/symbol line.
- Icons OK (trajectory fan, plant silhouette) without labels that repeat the equation.

### Layout / alignment
- Two columns; step \(n\) left **horizontally aligned** with step \(n\) right.
- Left column **identical** across the whole series.
- Right: gray = same as left; purple = changed or inserted.
- Inserted modules sit **between** numbered steps; do not skip or renumber (keep 1…8).
- Side feeds (e.g. ESMO→step 4) are small purple satellites with **one arrow + one symbol**, not a second spine.

### Content grounding
- Always read the paper card + extract (Alg. / Fig. framework) before generating.
- Show the **actual rewiring** (where \(f\), \(u\), or selection changes), not generic “adaptation” wording.
- High fidelity + correct architecture; if those conflict, fix architecture first then regenerate fidelity.

---

## Fixed layout

```
Title: Nominal MPPI  vs  [METHOD]   (short; citation in smaller type)
Optional subtitle: ONE equation contrast only (e.g. f_nom  vs  f(·;θ̂))

LEFT (teal)                         RIGHT (muted + purple deltas)
1 x_k                               1 x_k
2 Ū                                 2 …
3 u⁽ⁱ⁾=ū+ε                          3 …
4 x⁺=f_nom(x,u)                     4 [purple] changed f / insert
5 S_i                               5 …
6 w_i → ū                           6 …
7 u_k                               7 …
8 recede                            8 …

BOTTOM: three chips (symbols preferred)
```

---

## Fill sheet (copy per paper)

```yaml
paper_id:
method_name:
citation_short:
# accent is always purple for contributions
contrast_eq:          # e.g. "f_nom  vs  f(·; θ̂)"
stages:               # same | modified | inserted_before | inserted_after
changed_blocks:       # stage + equation only (no prose note)
chip_where:           # symbol line
chip_unchanged:       # symbol line
chip_uncertainty:     # symbol line
omit:                 # what not to draw
```

---

## Image-gen prompt skeleton

```
High-fidelity scientific architecture comparison, 16:9, soft paper, teal/slate cards, purple accent ONLY for changed blocks (no gold, no yellow, no green, no red). Match visual polish of reference L1 figure.

Title: Nominal MPPI vs [METHOD] ([CITE])
Subtitle: [CONTRAST_EQ] only — no sentence.

STRICT: steps 1–8 left and right on identical horizontal rows. Math-first: cards show numbers + equations/symbols, not paragraphs. No novelty speech bubbles. No multi-line captions. No footer essays.

LEFT teal Nominal MPPI (Williams) — identical every figure:
1  x_k
2  Ū
3  u^{(i)}=ū+ε
4  x⁺=f_nom(x,u)  [tiny trajectory fan]
5  S_i
6  w_i → ū
7  u_k
8  shift Ū
Plant. Dashed feedback.

RIGHT [METHOD]: same 1–8; unchanged = muted gray; changed/inserted = purple with equations only:
[CHANGED_EQUATIONS]

BOTTOM three chips (label + equation each, ≤6 words of English total per chip):
• plug: …
• same: …
• uncertainty: …

Omit: [OMIT]. No sticky notes. No other papers.
```

---

## Completed figures

| Paper | File | Notes |
|-------|------|-------|
| L1-MPPI | [`compare_l1_vs_nominal.jpg`](compare_l1_vs_nominal.jpg) | Math-first; \(u=u_{\mathrm{base}}+u_{L1}\); purple |
| DA-MPPI | [`compare_da_vs_nominal.jpg`](compare_da_vs_nominal.jpg) | Math-first; ESMO \(\hat d\to 4\); purple |
| LLA-MPPI | [`compare_lla_vs_nominal.jpg`](compare_lla_vs_nominal.jpg) | Math-first, purple |
| PRMPPI | [`compare_prmippi_vs_nominal.jpg`](compare_prmippi_vs_nominal.jpg) | SVGD \(\theta^{(1:P)}\) + \(N_U\parallel R_U\) + CP switch |
| RMPPI | [`compare_rmppi_vs_nominal.jpg`](compare_rmppi_vs_nominal.jpg) | \((x,x^*)+k(\cdot)\); AIS; \(F_{\mathrm{MC}}\le\alpha\) |
| Shield / CVaR | [`compare_shield_cvar_vs_nominal.jpg`](compare_shield_cvar_vs_nominal.jpg) | \(S\mapsto\mathrm{CVaR}_\alpha(S)\); \(u\leftarrow\Pi_{\mathrm{CBF}}\) |
| VIMPPI | [`compare_vimppi_vs_nominal.jpg`](compare_vimppi_vs_nominal.jpg) | \(\Phi_{\mathrm{Euler}}\mapsto\Phi_{\mathrm{VI}}\) in step 4 |
| CCS-Tube | [`compare_tube_vs_nominal.jpg`](compare_tube_vs_nominal.jpg) | CCS after MPPI; \((\bar x,\Sigma)\); chance constraints |
| Xin / Wiebe | [`compare_plant_xin_wiebe.jpg`](compare_plant_xin_wiebe.jpg) | Plant baselines (not MPPI rewires) |

---

## Series status
Core + extras complete.
