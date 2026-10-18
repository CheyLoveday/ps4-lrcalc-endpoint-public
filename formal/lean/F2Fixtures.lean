import CarfProofs.Projects.PS4LR.BetaBinomial

open CarfProofs.Projects.PS4LR

-- General endpoints, not merely a finite table.
example (α β : ℕ) (hα : 1 ≤ α) (hβ : 1 ≤ β) :
    regularizedIncompleteBeta α β 0 = 0 := by
  rw [regularizedIncompleteBeta_eq_upperTail α β hα hβ 0 (by norm_num) (by norm_num),
    ← betaTailPolynomial_eval, betaTailPolynomial_zero _ _ hα]

example (α β : ℕ) (hα : 1 ≤ α) (hβ : 1 ≤ β) :
    regularizedIncompleteBeta α β 1 = 1 := by
  rw [regularizedIncompleteBeta_eq_upperTail α β hα hβ 1 (by norm_num) (by norm_num),
    betaTail_one α β hβ]

example (p : ℝ) (hp0 : 0 ≤ p) (hp1 : p ≤ 1) :
    regularizedIncompleteBeta 1 1 p = p := by
  rw [regularizedIncompleteBeta_eq_upperTail 1 1 (by norm_num) (by norm_num) p hp0 hp1]
  norm_num [betaBinomialUpperTail, betaBinomialSize]

example : regularizedIncompleteBeta 1 3 (1 / 3) = 19 / 27 := by
  rw [regularizedIncompleteBeta_eq_upperTail 1 3 (by norm_num) (by norm_num)
    (1 / 3) (by norm_num) (by norm_num)]
  norm_num [betaBinomialUpperTail, betaBinomialSize, Finset.sum_Icc_succ_top, Nat.choose]

example : regularizedIncompleteBeta 3 1 (1 / 3) = 1 / 27 := by
  rw [regularizedIncompleteBeta_eq_upperTail 3 1 (by norm_num) (by norm_num)
    (1 / 3) (by norm_num) (by norm_num)]
  norm_num [betaBinomialUpperTail, betaBinomialSize]

example : regularizedIncompleteBeta 2 3 (1 / 2) = 11 / 16 := by
  rw [regularizedIncompleteBeta_eq_upperTail 2 3 (by norm_num) (by norm_num)
    (1 / 2) (by norm_num) (by norm_num)]
  norm_num [betaBinomialUpperTail, betaBinomialSize, Finset.sum_Icc_succ_top, Nat.choose]

example : 1 - regularizedIncompleteBeta 3 2 (1 / 2) = 11 / 16 := by
  rw [one_sub_regularizedIncompleteBeta_eq_lowerTail 3 2 (by norm_num) (by norm_num)
    (1 / 2) (by norm_num) (by norm_num)]
  norm_num [betaBinomialLowerTail, betaBinomialSize, Finset.sum_Icc_succ_top, Nat.choose]

-- Empty study, a=0, a=n, and an asymmetric interior posterior.
example : regularizedIncompleteBeta (0 + 1) (0 - 0 + 1) (1 / 2) = 1 / 2 := by
  have h := (posterior_regularizedIncompleteBeta_tails 0 0 (by omega)
    (1 / 2) (by norm_num) (by norm_num)).1
  norm_num at h ⊢
  exact h

example : regularizedIncompleteBeta (0 + 1) (4 - 0 + 1) (1 / 2) = 31 / 32 := by
  have h := (posterior_regularizedIncompleteBeta_tails 0 4 (by omega)
    (1 / 2) (by norm_num) (by norm_num)).2
  norm_num at h ⊢
  linarith

example : regularizedIncompleteBeta (4 + 1) (4 - 4 + 1) (1 / 2) = 1 / 32 := by
  have h := (posterior_regularizedIncompleteBeta_tails 4 4 (by omega)
    (1 / 2) (by norm_num) (by norm_num)).1
  norm_num at h ⊢
  exact h

example : regularizedIncompleteBeta (2 + 1) (5 - 2 + 1) (1 / 2) = 21 / 32 := by
  have h := (posterior_regularizedIncompleteBeta_tails 2 5 (by omega)
    (1 / 2) (by norm_num) (by norm_num)).2
  norm_num [Finset.sum_Icc_succ_top, Nat.choose] at h ⊢
  linarith
