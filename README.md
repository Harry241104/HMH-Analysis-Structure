# HMH Analysis Structure

**Structural analysis of 2D and 3D offshore frames under wave and current loading (Morison equation), using the direct stiffness method.**

![3D structural model](docs/gambar/model_struktur_3d.png)

---

## Background

I built this program as an Ocean Engineering student to compute the response of simple offshore structures (such as jacket legs or submerged frames) to wave and current loads. It started as a MATLAB script (`matlab/Coding_besar_rapi.m`) and grew into a Python desktop application with a graphical interface, automatic reports, and wave animation.

> The application interface and the user manual are currently in Indonesian.

## Features

- **2D mode** (plane frame X-Y, 3 DOF per joint) and **3D mode** (space frame X-Y-Z, 6 DOF per joint, 12-DOF space beam elements).
- **Wave + current loading** using the Morison equation in vector form, valid for members in any orientation (vertical, horizontal, inclined).
  - Linear (Airy) wave kinematics, wave number from the dispersion relation (Newton-Raphson).
  - Power-law current profile.
  - Analyse a chosen wave phase, or scan the wave cycle to find the most critical phase.
- **Additional loads**: point loads on joints and trapezoidal distributed loads on elements.
- **Results**: joint displacements, support reactions, member end forces, bending moment / shear / axial diagrams, deformed shape, and a simple von Mises stress check for pipe sections.
- **3D animation** of the wave travelling through the structure, with elements coloured by Morison load intensity; can be saved as a GIF.
- **Output** to a formatted Excel workbook and a PDF report (Microsoft Excel not required).
- Excel input (`joint.xlsx`, `member.xlsx`), input templates, project save/open (`.hmh`), light/dark theme.

| 3D wave animation | Dark theme |
|---|---|
| ![3D animation](docs/gambar/anim_gawang_3d.gif) | ![Dark theme](docs/gambar/frame_jacket_dark.png) |

## Quick start (Windows)

1. Go to the [**Releases**](../../releases) page and download `HMH_Analysis_Structure_v2.1_Windows.zip` (application, manual, and example inputs).
2. Extract the zip and open the extracted folder.
3. Double-click `HMH_Analysis_Structure_v2.1.exe`, choose **2D** or **3D** mode, enter the wave parameters (H, T, water depth, Cm, Cd, current), and run the analysis.

> Windows may show a SmartScreen warning because the app is not digitally signed. Click **More info → Run anyway**.

Full guide (input format, coordinate systems, formulas, worked example): [`docs/Manual_Pengguna_HMH_Analysis_Structure.pdf`](docs/Manual_Pengguna_HMH_Analysis_Structure.pdf) (Indonesian).

## Running from source

Requires Python 3.11 or newer. Run the commands below one at a time from inside the `program_python` folder.

**Windows** (PowerShell or Command Prompt)

```powershell
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python morison_app.py
```

**macOS / Linux**

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python morison_app.py
```

The first two lines are only needed once. After that, the last line is enough to start the program.

Building the `.exe` yourself (Windows):

```powershell
.venv\Scripts\pip install pyinstaller
.\bangun_exe.bat
```

## Input format

| File | Columns |
|---|---|
| `joint.xlsx` (3D) | No, x, y, z, restraints dx dy dz Mx My Mz (1 = free, 0 = fixed), point loads Fx Fy Fz Mx My Mz |
| `member.xlsx` (3D) | No, Joint 1, Joint 2, outer diameter D (m), wall thickness (m), E (kPa), ν |
| `joint_2d.xlsx` | No, x, y, restraints dx dy rz, point loads Fx Fy M |
| `member_2d.xlsx` | No, Joint 1, Joint 2, outer diameter D (m), wall thickness (m), E (kPa) |

Units: kN, m, kPa, s. Axes: Y = wave propagation direction, Z upward, z = 0 at mean water level (MWL).

## Repository structure

```
program_python/   application source code (Python, Tkinter + matplotlib + numpy)
contoh_input/     example joint & member Excel files (2D and 3D)
matlab/           original MATLAB version
docs/             user manual and images
```

## Limitations

Linear static analysis at a single wave phase. Dynamic effects, buckling, hydrostatic pressure, soil-structure interaction, and code safety factors are not included. The stress check is simplified and intended for learning purposes.

## License

[MIT](LICENSE)
