# Discovered Issues

- [TASK 1] No post-hoc calibrator passed the Brier/ECE/log-loss gate; v3.1 remains production.
- [TASK 2] Draw top-class recall is currently zero; draw probabilities are calibrated globally but not discriminative by argmax.
- [TASK 3] No heavy-favorite adjustment passed the strict high-favorite/balanced gate.
- [TASK 9] Top weight-grid candidates cannot be clean-promoted until historical as-of snapshots exist.
- [TASK B] Requested draw post-processing grids did not meet the session gate: thresholding reaches draw_F1 >= 0.15 but degrades home/away decisions and ECE; draw isotonic preserves Brier but draw_F1 remains below 0.15.
