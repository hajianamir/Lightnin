"""Monte Carlo comparison of ratio-of-means and mean-of-ratio UQ estimators."""

import numpy as np

SAMPLE_COUNT = 200_000
CONDITIONAL_SAMPLE_COUNT = 400_000
KI = 0.06

rng = np.random.default_rng(42)
path_lengths = rng.normal(10.0, 1.0, SAMPLE_COUNT)
coefficient_kc = np.clip(rng.normal(0.5, 0.06, SAMPLE_COUNT), 0.15, 0.95)
coefficient_km = rng.uniform(0.85, 1.0, SAMPLE_COUNT)
separation_distance = KI * (coefficient_kc / coefficient_km) * path_lengths
variance_separation = float(np.var(separation_distance))
mean_path_length = float(np.mean(path_lengths))
mean_coefficient_kc = float(np.mean(coefficient_kc))
mean_coefficient_km = float(np.mean(coefficient_km))

# Reproduce the implemented plug-in (ratio-of-means) sensitivity estimates.
code_path_length = min(
    1.0,
    max(
        0.0,
        np.var(KI * (mean_coefficient_kc / mean_coefficient_km) * path_lengths)
        / variance_separation,
    ),
)
code_coefficient_kc = min(
    1.0,
    max(
        0.0,
        np.var(KI * (coefficient_kc / mean_coefficient_km) * mean_path_length)
        / variance_separation,
    ),
)
code_coefficient_km = min(
    1.0,
    max(
        0.0,
        np.var(KI * (mean_coefficient_kc / coefficient_km) * mean_path_length)
        / variance_separation,
    ),
)

# Compare against mean-of-ratio conditional expectations for independent inputs.
conditional_rng = np.random.default_rng(7)
sampled_kc = conditional_rng.normal(0.5, 0.06, CONDITIONAL_SAMPLE_COUNT)
sampled_km = conditional_rng.uniform(0.85, 1.0, CONDITIONAL_SAMPLE_COUNT)
sampled_length = conditional_rng.normal(10.0, 1.0, CONDITIONAL_SAMPLE_COUNT)
mean_kc_over_km = float(np.mean(sampled_kc / sampled_km))
mean_length_over_km = float(np.mean(sampled_length / sampled_km))
mean_sampled_length = float(np.mean(sampled_length))
true_path_length = np.var(KI * mean_kc_over_km * sampled_length) / variance_separation
true_coefficient_kc = np.var(KI * sampled_kc * mean_length_over_km) / variance_separation
true_coefficient_km = (
    np.var(KI * mean_coefficient_kc * mean_sampled_length / sampled_km) / variance_separation
)

print("CODE plug-in vs TRUE Var(E[s|Xi])/Var(s):")
print(f"  length: code={code_path_length:.4f}  true={true_path_length:.4f}")
print(f"  kc:     code={code_coefficient_kc:.4f}  true={true_coefficient_kc:.4f}")
print(f"  km:     code={code_coefficient_km:.4f}  true={true_coefficient_km:.4f}")
print(
    f"  sum:    code={code_path_length + code_coefficient_kc + code_coefficient_km:.4f} "
    f"true={true_path_length + true_coefficient_kc + true_coefficient_km:.4f}"
)
