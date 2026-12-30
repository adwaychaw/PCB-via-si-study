# PCB via signal integrity study

I modeled a PCB via in Ansys HFSS, ran a nine-run design of experiments (DOE) from Python, and used the result to choose a better via. Shrinking the antipad from 1.0 mm to 0.9 mm improved the worst simulated S11 up to 20 GHz from **-24.2 dB to -28.4 dB**.

All results are simulated. No board has been built or measured yet.

![S11 and TDR before and after](figures/before_after.png)

## What I found

- **Antipad size and ground via spacing have to be chosen together.** Their interaction was the largest effect on S11 at 10 GHz, about 59% of the variation.
- **A larger antipad is not always better.** With ground vias 0.9 mm away it changed S11 by about -2 dB. With ground vias 1.5 mm away it made S11 13.6 dB worse.
- **The best design at 10 GHz was the worst of the nine at 20 GHz.** Checking the full sweep changed how the finalists compared.

| Design | Pad / antipad / ground spacing (mm) | S11 at 10 GHz | Worst S11, 0.1-20 GHz |
| --- | --- | --- | --- |
| Starting via | 0.55 / 1.0 / 1.2 | -24.5 dB | -24.2 dB |
| **Design A (chosen)** | 0.55 / 0.9 / 1.2 | -31.2 dB | **-28.4 dB** |
| Design B | 0.55 / 0.8 / 1.4 | -31.6 dB | -17.5 dB |
| Run HLH | 0.60 / 0.8 / 1.5 | -32.0 dB | -14.6 dB |

![DOE effects, interaction and balance](figures/doe_analysis.png)

## The model

A 10 mm, 50 ohm microstrip drops from the top layer to the bottom layer of a 1.59 mm, 4-layer FR-4 board through one via, with four ground vias around it.

![Via geometry](figures/via_geometry.png)

## How I checked it

1. A straight trace matched hand calculations: impedance within 1%, delay within 3%.
2. I tightened the mesh after two identical ports disagreed by 1.4%. S11 moved by 1.8 dB, so I treat differences under about 2 dB as noise.
3. The script reproduced my manual result for the starting via before I ran the DOE.
4. Two designs outside the original nine runs confirmed the prediction.
5. All runs converged below a Delta S of 0.01.

The full write-up, including limitations, is in [report/report.pdf](report/report.pdf).

## Run the analysis (no HFSS needed)

The S-parameters from all 11 runs are in `data/`.

```
pip install -r requirements.txt
cd scripts
python analyze_doe.py ../data/doe_results.csv
python plot_final.py ../data
```

Plots are saved in `data/`.

##  To re-run the simulations

Ansys Electronics Desktop is necessary. I used the 2025 R2 student version.

1. Set `PROJECT` near the top of `scripts/via_doe.py` to the location of `model/day2_via.aedt`.
2. Close HFSS, then run these from `scripts/`:

```
python via_doe.py check    # starting via only
python via_doe.py all      # all nine runs
python confirm_run.py      # designs A and B
```

## Files

| Path | Contents |
| --- | --- |
| `scripts/via_doe.py` | Sets dimensions, solves in HFSS, exports S-parameters |
| `scripts/confirm_run.py` | Runs the two confirmation designs |
| `scripts/analyze_doe.py` | Effects, interactions and predictions |
| `scripts/plot_final.py` | Before-and-after plot |
| `data/` | S-parameters (`.s2p`), convergence reports (`.conv`) and results table |
| `model/` | HFSS project |

Run names give low (L) or high (H) for pad, antipad and ground spacing, in that order.

## Limitations

- Solder mask and copper roughness are not modeled, and the dielectric constant does not change with frequency.
- Designs were ranked at 10 GHz. Behavior up to 20 GHz was checked afterward.
- The model assumes straight-line behavior between the low and high settings.

## Credits

The Python scripts were written with AI assistance (Claude).
