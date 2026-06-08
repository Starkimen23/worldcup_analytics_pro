# Model Draw Calibration Audit

## Executive Summary

Production remains unchanged. The draw issue is mostly a decision-rule issue, not a catastrophic probability-calibration issue: draw probabilities are usually in the 0.20-0.30 band, while one of home/away remains larger, so argmax never chooses draw.

No production change recommended. Keep v3.1 and treat the best draw model as research-only.

## 1. Why the Model Does Not Predict Draws as Argmax

- Max draw probability in current CV holdout diagnostics: 0.3155.
- P90 draw probability: 0.2607.
- Average draw probability: 0.2282; actual draw rate: 0.2388.
- Average total lambda: 2.7778; average absolute lambda gap: 0.7615.

Independent Poisson can assign a meaningful draw probability while still making draw the third or second class. With total goals near the current baseline and even modest rating/lambda separation, the diagonal scoreline mass rarely exceeds the stronger side's win mass.

## 2. Mathematical Diagnosis

- Lambdas too separated? Yes, for favorites; rating/lambda separation pushes win mass above draw mass. In balanced bins, calibration is closer but argmax still favors a side.
- Baseline goals too high? Partly. Higher total goals mechanically reduce diagonal mass, but observed draw probabilities are close to empirical draw rates, so it is not the only driver.
- Missing Dixon-Coles correlation? Plausible but not proven. The current independent Poisson has no low-score correlation; Dixon-Coles style candidates were tested as shadow models.
- Posterior calibration problem? Not primarily. Prior post-processing could move F1 but hurt ECE/home-away, and fold-specific calibration did not clear robust gates.
- max_goals truncation / normalization problem? No. max_goals truncation is negligible.
- Forced winner by argmax? Yes. This is the most direct classification reason: draw probability is capped around 0.3155, below home/away in almost every match.
- Balanced-bin check: avg predicted draw=0.2560, observed draw=0.3153.

Rating-gap summary:

| rating_gap_bin | n_matches | actual_draw_rate | avg_predicted_draw_probability | avg_lambda_total | avg_lambda_abs_diff | avg_rating_gap | argmax_draw_rate | brier_score | log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0-3 | 34 | 0.264706 | 0.257065 | 2.699897 | 0.175903 | 1.459412 | 0 | 0.627581 | 1.043618 |
| 3-6 | 41 | 0.365854 | 0.254846 | 2.709932 | 0.254629 | 4.336098 | 0 | 0.669371 | 1.103828 |
| 6-10 | 62 | 0.225806 | 0.252169 | 2.720882 | 0.328695 | 7.874516 | 0 | 0.628075 | 1.044295 |
| 10-15 | 76 | 0.197368 | 0.24365 | 2.746504 | 0.540493 | 12.339605 | 0 | 0.588037 | 0.988071 |
| 15-24 | 101 | 0.316832 | 0.230082 | 2.77128 | 0.825385 | 19.300792 | 0 | 0.58524 | 0.979957 |
| 24-40 | 101 | 0.178218 | 0.198252 | 2.848709 | 1.261285 | 30.853663 | 0 | 0.457194 | 0.801622 |
| 40+ | 33 | 0.121212 | 0.170652 | 2.923697 | 1.5916 | 51.242121 | 0 | 0.359153 | 0.653728 |

Low-score matrix summary:

| index | match_id | year | home_team_name | away_team_name | actual_result | prob_draw | lambda_home | lambda_away | lambda_total | lambda_abs_diff | matrix_total_mass | truncation_missing_mass | draw_mass_normalized | home_win_mass_normalized | away_win_mass_normalized | zero_zero | one_one | two_two | three_three_plus | low_draw_0_0_1_1 | low_non_draw_1goal_margin | top_score_1 | top_score_1_probability | top_score_2 | top_score_2_probability | top_score_3 | top_score_3_probability |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| count | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 | 448 |
| unique | 448 |  | 66 | 68 | 3 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 7 |  | 10 |  | 10 |  |
| top | M-2002-01 |  | Brazil | Croatia | home_win |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1-1 |  | 1-0 |  | 2-1 |  |
| freq | 1 |  | 31 | 20 | 193 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 228 |  | 145 |  | 110 |  |
| mean |  | 2010 |  |  |  | 0.228201 | 1.497179 | 1.280574 | 2.777754 | 0.761504 | 0.999993 | 0.000007 | 0.228199 | 0.430732 | 0.341068 | 0.063725 | 0.107262 | 0.046789 | 0.010424 | 0.170986 | 0.17376 |  | 0.121981 |  | 0.108749 |  | 0.096951 |
| std |  | 8.008944 |  |  |  | 0.031998 | 0.475339 | 0.432298 | 0.21442 | 0.4955 | 0.000015 | 0.000015 | 0.032 | 0.190202 | 0.182194 | 0.015604 | 0.015775 | 0.010362 | 0.003512 | 0.025974 | 0.024424 |  | 0.016944 |  | 0.016149 |  | 0.009477 |
| min |  | 1998 |  |  |  | 0.0937 | 0.25 | 0.25 | 1.6892 | 0.0022 | 0.999878 | 0 | 0.093669 | 0.035102 | 0.020132 | 0.034253 | 0.035205 | 0.005954 | 0.000244 | 0.087248 | 0.115573 |  | 0.098829 |  | 0.085537 |  | 0.077942 |
| 25% |  | 2002 |  |  |  | 0.2106 | 1.127725 | 0.94355 | 2.656875 | 0.343325 | 0.999993 | 0.000001 | 0.210605 | 0.280474 | 0.188635 | 0.053275 | 0.098534 | 0.041105 | 0.008364 | 0.154944 | 0.156217 |  | 0.113546 |  | 0.098973 |  | 0.091929 |
| 50% |  | 2010 |  |  |  | 0.2371 | 1.48525 | 1.22295 | 2.7968 | 0.71215 | 0.999998 | 0.000002 | 0.237109 | 0.433042 | 0.312258 | 0.061005 | 0.111602 | 0.048977 | 0.010323 | 0.171586 | 0.170619 |  | 0.119279 |  | 0.106654 |  | 0.096233 |
| 75% |  | 2018 |  |  |  | 0.251725 | 1.8518 | 1.57735 | 2.9323 | 1.089075 | 0.999999 | 0.000007 | 0.251729 | 0.587482 | 0.469518 | 0.070167 | 0.118689 | 0.054552 | 0.012966 | 0.186708 | 0.186426 |  | 0.125216 |  | 0.113771 |  | 0.099796 |
| max |  | 2022 |  |  |  | 0.3155 | 2.7058 | 2.6131 | 3.3741 | 2.4558 | 1 | 0.000122 | 0.315521 | 0.886199 | 0.810148 | 0.184667 | 0.133711 | 0.063305 | 0.018768 | 0.287483 | 0.31194 |  | 0.265773 |  | 0.210506 |  | 0.184667 |

## 3. Candidate Evaluation

No candidate is promoted automatically. Candidates were fit inside temporal folds only.

| candidate | folds | draw_precision | draw_recall | draw_f1 | predicted_draw_rate | actual_draw_rate | accuracy | brier_score | brier_delta_vs_baseline | log_loss | log_loss_delta_vs_baseline | ece | ece_delta_vs_baseline | heavy_favorite_brier | heavy_favorite_brier_delta_vs_baseline | balanced_brier | strong_favorite_predicted_draw_rate | wc2010_2022_brier | wc2010_2022_brier_delta_vs_baseline | too_many_draws | degrades_strong_favorites | passes_robust_gate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| poisson_current | 16 | 0 | 0 | 0 | 0 | 0.230469 | 0.572266 | 0.556321 | 0 | 0.941468 | 0 | 0.110511 | 0 | 0.439928 | 0 | 0.663789 | 0 | 0.565196 | 0 | False | False | False |
| phase_draw_prior | 16 | 0 | 0 | 0 | 0 | 0.230469 | 0.572266 | 0.556323 | 0.000002 | 0.941466 | -0.000002 | 0.110562 | 0.000051 | 0.439899 | -0.000029 | 0.663805 | 0 | 0.565199 | 0.000003 | False | False | False |
| dynamic_draw_prior_by_rating_gap | 16 | 0 | 0 | 0 | 0 | 0.230469 | 0.572266 | 0.556332 | 0.000011 | 0.941484 | 0.000016 | 0.110535 | 0.000024 | 0.439901 | -0.000027 | 0.663787 | 0 | 0.565212 | 0.000016 | False | False | False |
| balanced_draw_inflation | 16 | 0 | 0 | 0 | 0 | 0.230469 | 0.572266 | 0.556629 | 0.000308 | 0.942009 | 0.000542 | 0.108076 | -0.002435 | 0.439932 | 0.000004 | 0.664732 | 0 | 0.565644 | 0.000448 | False | False | False |
| bivariate_low_score_correction | 16 | 0 | 0 | 0 | 0 | 0.230469 | 0.572266 | 0.556782 | 0.000461 | 0.942176 | 0.000709 | 0.110015 | -0.000496 | 0.440204 | 0.000276 | 0.663961 | 0 | 0.565866 | 0.00067 | False | False | False |
| fold_draw_isotonic_layer | 16 | 0.369792 | 0.080738 | 0.131148 | 0.041992 | 0.230469 | 0.575195 | 0.556924 | 0.000603 | 0.960768 | 0.0193 | 0.099494 | -0.011017 | 0.43913 | -0.000798 | 0.665692 | 0 | 0.570272 | 0.005076 | False | False | False |
| dixon_coles_low_score | 16 | 0 | 0 | 0 | 0 | 0.230469 | 0.572266 | 0.557012 | 0.000691 | 0.942555 | 0.001088 | 0.10963 | -0.000881 | 0.44026 | 0.000331 | 0.664162 | 0 | 0.5662 | 0.001004 | False | False | False |

Best non-production candidate by conservative calibration ordering: `phase_draw_prior`.

## 4. Segment Evaluation

| candidate | segment | n_matches | accuracy | draw_precision | draw_recall | draw_f1 | predicted_draw_rate | actual_draw_rate | brier_score | log_loss | ece | heavy_favorite_brier | balanced_brier | strong_favorite_predicted_draw_rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| poisson_current | group_stage | 768 | 0.572917 | 0 | 0 | 0 | 0 | 0.231771 | 0.557385 | 0.944009 | 0.052705 | 0.440658 | 0.65694 | 0 |
| poisson_current | knockout | 256 | 0.570312 | 0 | 0 | 0 | 0 | 0.226562 | 0.553129 | 0.933845 | 0.155828 | 0.433759 | 0.669242 | 0 |
| poisson_current | heavy_favorites | 373 | 0.713137 | 0 | 0 | 0 | 0 | 0.168901 | 0.439511 | 0.775424 | 0.06762 | 0.439511 | 0 | 0 |
| poisson_current | balanced_matches | 296 | 0.412162 | 0 | 0 | 0 | 0 | 0.287162 | 0.660847 | 1.08941 | 0.136991 | 0 | 0.660847 | 0 |
| poisson_current | underdogs | 437 | 0.656751 | 0 | 0 | 0 | 0 | 0.196796 | 0.483464 | 0.837619 | 0.071069 | 0.439359 | 0 | 0 |
| poisson_current | both_teams_xg | 786 | 0.558524 | 0 | 0 | 0 | 0 | 0.222646 | 0.567911 | 0.960188 | 0.053292 | 0.475475 | 0.665316 | 0 |
| poisson_current | fallback | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 0.098051 | 0.291106 | 0.252462 | 0.098051 | 0 | 0 |
| poisson_current | enriched | 757 | 0.549538 | 0 | 0 | 0 | 0 | 0.227213 | 0.572289 | 0.965337 | 0.049833 | 0.474277 | 0.665063 | 0 |
| poisson_current | 2010_plus | 704 | 0.56108 | 0 | 0 | 0 | 0 | 0.22017 | 0.565196 | 0.956227 | 0.068797 | 0.451939 | 0.663248 | 0 |
| poisson_current | 2018_plus | 384 | 0.578125 | 0 | 0 | 0 | 0 | 0.21875 | 0.55347 | 0.94403 | 0.064324 | 0.402917 | 0.668506 | 0 |
| phase_draw_prior | group_stage | 768 | 0.572917 | 0 | 0 | 0 | 0 | 0.231771 | 0.557398 | 0.944031 | 0.052786 | 0.44066 | 0.656948 | 0 |
| phase_draw_prior | knockout | 256 | 0.570312 | 0 | 0 | 0 | 0 | 0.226562 | 0.553098 | 0.933771 | 0.155838 | 0.433558 | 0.669284 | 0 |
| phase_draw_prior | heavy_favorites | 373 | 0.713137 | 0 | 0 | 0 | 0 | 0.168901 | 0.43948 | 0.775353 | 0.067701 | 0.43948 | 0 | 0 |
| phase_draw_prior | balanced_matches | 296 | 0.412162 | 0 | 0 | 0 | 0 | 0.287162 | 0.660866 | 1.089439 | 0.136999 | 0 | 0.660866 | 0 |
| phase_draw_prior | underdogs | 437 | 0.656751 | 0 | 0 | 0 | 0 | 0.196796 | 0.483473 | 0.83762 | 0.07111 | 0.439346 | 0 | 0 |
| phase_draw_prior | both_teams_xg | 786 | 0.558524 | 0 | 0 | 0 | 0 | 0.222646 | 0.567892 | 0.960145 | 0.053335 | 0.475379 | 0.665311 | 0 |
| phase_draw_prior | fallback | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 0.098051 | 0.291106 | 0.252462 | 0.098051 | 0 | 0 |
| phase_draw_prior | enriched | 757 | 0.549538 | 0 | 0 | 0 | 0 | 0.227213 | 0.572258 | 0.965276 | 0.049882 | 0.474158 | 0.665058 | 0 |
| phase_draw_prior | 2010_plus | 704 | 0.56108 | 0 | 0 | 0 | 0 | 0.22017 | 0.565199 | 0.956224 | 0.068813 | 0.451893 | 0.663276 | 0 |
| phase_draw_prior | 2018_plus | 384 | 0.578125 | 0 | 0 | 0 | 0 | 0.21875 | 0.55347 | 0.94403 | 0.064324 | 0.402917 | 0.668506 | 0 |
| dynamic_draw_prior_by_rating_gap | group_stage | 768 | 0.572917 | 0 | 0 | 0 | 0 | 0.231771 | 0.557387 | 0.944013 | 0.052738 | 0.440645 | 0.65691 | 0 |
| dynamic_draw_prior_by_rating_gap | knockout | 256 | 0.570312 | 0 | 0 | 0 | 0 | 0.226562 | 0.553169 | 0.933898 | 0.155828 | 0.43365 | 0.669299 | 0 |
| dynamic_draw_prior_by_rating_gap | heavy_favorites | 373 | 0.713137 | 0 | 0 | 0 | 0 | 0.168901 | 0.439482 | 0.775376 | 0.067671 | 0.439482 | 0 | 0 |
| dynamic_draw_prior_by_rating_gap | balanced_matches | 296 | 0.412162 | 0 | 0 | 0 | 0 | 0.287162 | 0.660844 | 1.089408 | 0.13695 | 0 | 0.660844 | 0 |
| dynamic_draw_prior_by_rating_gap | underdogs | 437 | 0.656751 | 0 | 0 | 0 | 0 | 0.196796 | 0.483515 | 0.837703 | 0.071051 | 0.43936 | 0 | 0 |
| dynamic_draw_prior_by_rating_gap | both_teams_xg | 786 | 0.558524 | 0 | 0 | 0 | 0 | 0.222646 | 0.56794 | 0.960237 | 0.05332 | 0.47543 | 0.665339 | 0 |
| dynamic_draw_prior_by_rating_gap | fallback | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 0.098051 | 0.291106 | 0.252462 | 0.098051 | 0 | 0 |
| dynamic_draw_prior_by_rating_gap | enriched | 757 | 0.549538 | 0 | 0 | 0 | 0 | 0.227213 | 0.572312 | 0.965378 | 0.049857 | 0.474226 | 0.665087 | 0 |
| dynamic_draw_prior_by_rating_gap | 2010_plus | 704 | 0.56108 | 0 | 0 | 0 | 0 | 0.22017 | 0.565212 | 0.95625 | 0.068761 | 0.451896 | 0.663245 | 0 |
| dynamic_draw_prior_by_rating_gap | 2018_plus | 384 | 0.578125 | 0 | 0 | 0 | 0 | 0.21875 | 0.55347 | 0.94403 | 0.064324 | 0.402917 | 0.668506 | 0 |
| balanced_draw_inflation | group_stage | 768 | 0.572917 | 0 | 0 | 0 | 0 | 0.231771 | 0.557935 | 0.944837 | 0.054193 | 0.440664 | 0.659029 | 0 |
| balanced_draw_inflation | knockout | 256 | 0.570312 | 0 | 0 | 0 | 0 | 0.226562 | 0.552713 | 0.933528 | 0.136526 | 0.433755 | 0.668109 | 0 |
| balanced_draw_inflation | heavy_favorites | 373 | 0.713137 | 0 | 0 | 0 | 0 | 0.168901 | 0.439515 | 0.775435 | 0.067621 | 0.439515 | 0 | 0 |
| balanced_draw_inflation | balanced_matches | 296 | 0.412162 | 0 | 0 | 0 | 0 | 0.287162 | 0.661912 | 1.091276 | 0.109746 | 0 | 0.661912 | 0 |
| balanced_draw_inflation | underdogs | 437 | 0.656751 | 0 | 0 | 0 | 0 | 0.196796 | 0.48347 | 0.837633 | 0.071071 | 0.439364 | 0 | 0 |
| balanced_draw_inflation | both_teams_xg | 786 | 0.558524 | 0 | 0 | 0 | 0 | 0.222646 | 0.568208 | 0.960745 | 0.043316 | 0.475479 | 0.66627 | 0 |
| balanced_draw_inflation | fallback | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 0.098055 | 0.291118 | 0.252471 | 0.098055 | 0 | 0 |
| balanced_draw_inflation | enriched | 757 | 0.549538 | 0 | 0 | 0 | 0 | 0.227213 | 0.572678 | 0.966049 | 0.040514 | 0.474281 | 0.666293 | 0 |
| balanced_draw_inflation | 2010_plus | 704 | 0.56108 | 0 | 0 | 0 | 0 | 0.22017 | 0.565644 | 0.957014 | 0.057343 | 0.451946 | 0.664823 | 0 |
| balanced_draw_inflation | 2018_plus | 384 | 0.578125 | 0 | 0 | 0 | 0 | 0.21875 | 0.553665 | 0.944318 | 0.063031 | 0.402929 | 0.669188 | 0 |
| bivariate_low_score_correction | group_stage | 768 | 0.572917 | 0 | 0 | 0 | 0 | 0.231771 | 0.558055 | 0.945163 | 0.05124 | 0.441297 | 0.657647 | 0 |
| bivariate_low_score_correction | knockout | 256 | 0.570312 | 0 | 0 | 0 | 0 | 0.226562 | 0.552964 | 0.933218 | 0.137962 | 0.432495 | 0.6684 | 0 |
| bivariate_low_score_correction | heavy_favorites | 373 | 0.713137 | 0 | 0 | 0 | 0 | 0.168901 | 0.439834 | 0.775771 | 0.05539 | 0.439834 | 0 | 0 |
| bivariate_low_score_correction | balanced_matches | 296 | 0.412162 | 0 | 0 | 0 | 0 | 0.287162 | 0.661062 | 1.089856 | 0.126764 | 0 | 0.661062 | 0 |
| bivariate_low_score_correction | underdogs | 437 | 0.656751 | 0 | 0 | 0 | 0 | 0.196796 | 0.484109 | 0.838621 | 0.056336 | 0.439953 | 0 | 0 |
| bivariate_low_score_correction | both_teams_xg | 786 | 0.558524 | 0 | 0 | 0 | 0 | 0.222646 | 0.568399 | 0.960916 | 0.050202 | 0.475517 | 0.665481 | 0 |
| bivariate_low_score_correction | fallback | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 0.098055 | 0.291118 | 0.252471 | 0.098055 | 0 | 0 |
| bivariate_low_score_correction | enriched | 757 | 0.549538 | 0 | 0 | 0 | 0 | 0.227213 | 0.57272 | 0.965963 | 0.047693 | 0.474241 | 0.665389 | 0 |
| bivariate_low_score_correction | 2010_plus | 704 | 0.56108 | 0 | 0 | 0 | 0 | 0.22017 | 0.565866 | 0.957257 | 0.056705 | 0.452414 | 0.663564 | 0 |
| bivariate_low_score_correction | 2018_plus | 384 | 0.578125 | 0 | 0 | 0 | 0 | 0.21875 | 0.553957 | 0.944787 | 0.058589 | 0.404002 | 0.668368 | 0 |
| fold_draw_isotonic_layer | group_stage | 768 | 0.576823 | 0.432432 | 0.089888 | 0.148838 | 0.048177 | 0.231771 | 0.557115 | 0.967171 | 0.052598 | 0.438146 | 0.660221 | 0 |
| fold_draw_isotonic_layer | knockout | 256 | 0.570312 | 0.5 | 0.051724 | 0.09375 | 0.023438 | 0.226562 | 0.556349 | 0.941561 | 0.121692 | 0.443704 | 0.667925 | 0 |
| fold_draw_isotonic_layer | heavy_favorites | 373 | 0.713137 | 0 | 0 | 0 | 0 | 0.168901 | 0.43907 | 0.8229 | 0.060995 | 0.43907 | 0 | 0 |
| fold_draw_isotonic_layer | balanced_matches | 296 | 0.408784 | 0.416667 | 0.176471 | 0.247934 | 0.121622 | 0.287162 | 0.662668 | 1.091681 | 0.095114 | 0 | 0.662668 | 0 |
| fold_draw_isotonic_layer | underdogs | 437 | 0.665904 | 1 | 0.046512 | 0.08889 | 0.009153 | 0.196796 | 0.480985 | 0.875792 | 0.059084 | 0.438442 | 0 | 0 |
| fold_draw_isotonic_layer | both_teams_xg | 786 | 0.557252 | 0.32 | 0.045714 | 0.08 | 0.031807 | 0.222646 | 0.570113 | 0.960428 | 0.031609 | 0.472827 | 0.670379 | 0 |
| fold_draw_isotonic_layer | fallback | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 0.02466 | 0.117322 | 0.110652 | 0.02466 | 0 | 0 |
| fold_draw_isotonic_layer | enriched | 757 | 0.548217 | 0.32 | 0.046512 | 0.081219 | 0.033025 | 0.227213 | 0.57421 | 0.965688 | 0.026768 | 0.471375 | 0.669486 | 0 |
| fold_draw_isotonic_layer | 2010_plus | 704 | 0.556818 | 0.333333 | 0.058065 | 0.098902 | 0.038352 | 0.22017 | 0.570272 | 0.992515 | 0.051906 | 0.45734 | 0.667598 | 0 |
| fold_draw_isotonic_layer | 2018_plus | 384 | 0.5625 | 0.166667 | 0.035714 | 0.058823 | 0.046875 | 0.21875 | 0.560299 | 0.948926 | 0.06453 | 0.404482 | 0.686564 | 0 |
| dixon_coles_low_score | group_stage | 768 | 0.572917 | 0 | 0 | 0 | 0 | 0.231771 | 0.55837 | 0.945777 | 0.051481 | 0.441496 | 0.658023 | 0 |
| dixon_coles_low_score | knockout | 256 | 0.570312 | 0 | 0 | 0 | 0 | 0.226562 | 0.552937 | 0.932891 | 0.13644 | 0.432037 | 0.668346 | 0 |
| dixon_coles_low_score | heavy_favorites | 373 | 0.713137 | 0 | 0 | 0 | 0 | 0.168901 | 0.439924 | 0.775876 | 0.059636 | 0.439924 | 0 | 0 |
| dixon_coles_low_score | balanced_matches | 296 | 0.412162 | 0 | 0 | 0 | 0 | 0.287162 | 0.661301 | 1.09026 | 0.122918 | 0 | 0.661301 | 0 |
| dixon_coles_low_score | underdogs | 437 | 0.656751 | 0 | 0 | 0 | 0 | 0.196796 | 0.484314 | 0.83901 | 0.057604 | 0.440173 | 0 | 0 |
| dixon_coles_low_score | both_teams_xg | 786 | 0.558524 | 0 | 0 | 0 | 0 | 0.222646 | 0.568644 | 0.961295 | 0.04948 | 0.475588 | 0.665704 | 0 |
| dixon_coles_low_score | fallback | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 0.098055 | 0.291118 | 0.252471 | 0.098055 | 0 | 0 |
| dixon_coles_low_score | enriched | 757 | 0.549538 | 0 | 0 | 0 | 0 | 0.227213 | 0.572968 | 0.966321 | 0.046938 | 0.474283 | 0.665689 | 0 |
| dixon_coles_low_score | 2010_plus | 704 | 0.56108 | 0 | 0 | 0 | 0 | 0.22017 | 0.5662 | 0.957808 | 0.055677 | 0.452545 | 0.663918 | 0 |
| dixon_coles_low_score | 2018_plus | 384 | 0.578125 | 0 | 0 | 0 | 0 | 0.21875 | 0.554148 | 0.945158 | 0.056704 | 0.404285 | 0.668367 | 0 |

## 5. Draw Reliability

Reliability buckets are written to `data/processed/diagnostics/draw_reliability_buckets.csv`.

| candidate | segment | bucket | bucket_left | bucket_right | n_matches | avg_predicted_draw_probability | observed_draw_rate | calibration_gap | absolute_gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| poisson_current | global | 0.000-0.100 | 0 | 0.1 | 4 | 0.0951 | 0 | 0.0951 | 0.0951 |
| poisson_current | global | 0.100-0.150 | 0.1 | 0.15 | 14 | 0.14125 | 0 | 0.14125 | 0.14125 |
| poisson_current | global | 0.150-0.200 | 0.15 | 0.2 | 173 | 0.181208 | 0.132948 | 0.04826 | 0.04826 |
| poisson_current | global | 0.200-0.225 | 0.2 | 0.225 | 186 | 0.212981 | 0.198925 | 0.014056 | 0.014056 |
| poisson_current | global | 0.225-0.250 | 0.225 | 0.25 | 363 | 0.239157 | 0.250689 | -0.011532 | 0.011532 |
| poisson_current | global | 0.250-0.275 | 0.25 | 0.275 | 272 | 0.258822 | 0.286765 | -0.027943 | 0.027943 |
| poisson_current | global | 0.275-0.300 | 0.275 | 0.3 | 10 | 0.2871 | 0.5 | -0.2129 | 0.2129 |
| poisson_current | global | 0.300-0.350 | 0.3 | 0.35 | 2 | 0.3155 | 1 | -0.6845 | 0.6845 |
| poisson_current | global | 0.350-0.400 | 0.35 | 0.4 | 0 |  |  |  |  |
| poisson_current | global | 0.400-1.000 | 0.4 | 1 | 0 |  |  |  |  |

## 6. Should We Change the Model?

Not yet. A structural draw model should only replace production if it improves draw recognition without worsening Brier, LogLoss, ECE, strong favorites, and WC 2010-2022 generalization. The tested candidates do not clear all of those bars together.

## 7. How to Explain This in the App

Say that draw is included in the probability distribution, but the top pick is the single most likely outcome, and football draws often sit around 20-30% even in balanced matches. Show draw probability visibly instead of implying the model can reliably classify exact draws.

## 8. Commercial Claims to Avoid

- Avoid claiming the model predicts draws accurately as top outcomes.
- Avoid claiming leakage-free historical validation until as-of feature snapshots exist.
- Avoid claiming WC-specific calibration is solved; WC 2010-2022 remains harder than the general holdout.
- Avoid presenting a shadow draw candidate as production-ready.
