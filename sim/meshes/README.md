# Simulation meshes (metres, binary STL)

Use the SolidWorks joint CS as the STL output coordinate system:
- origin at the hinge centre (mid-plane between plates)
- +X toward the next joint
- +Z along the pin

`raw/` holds the last SolidWorks export (`link1-components.STL`, `link2-components.STL`
copied as `link1-shoulder-joint.stl` / `link2-elbow-joint.stl`).
`python sim/align_meshes.py` copies them into this folder. With identity
`visual:` poses in `params/acrobat_plant.yaml` there is no extra rotation.
