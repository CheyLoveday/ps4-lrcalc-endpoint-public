import CarfProofs.Projects.PS4LR.BetaBinomial

namespace CarfProofs.Projects.PS4LR

/-- The manuscript kernel, with natural observed counts. -/
noncomputable def scoreKernel (a n : ℕ) (t : ℝ) : ℝ := t ^ a * (1 - t) ^ (n - a)

noncomputable def scoreLower (a n : ℕ) (p : ℝ) : ℝ :=
  ∫ t in (0 : ℝ)..p, scoreKernel a n t

noncomputable def scoreUpper (a n : ℕ) (p : ℝ) : ℝ :=
  ∫ t in p..(1 : ℝ), scoreKernel a n t

/-- Finite-score claims require a strictly positive denominator. -/
noncomputable def integratedScore (a n : ℕ) (u v : ℝ) : ℝ :=
  scoreUpper a n u / scoreLower a n v

theorem scoreKernel_continuous (a n : ℕ) : Continuous (scoreKernel a n) := by
  unfold scoreKernel
  fun_prop

theorem scoreKernel_nonneg (a n : ℕ) (t : ℝ) (ht : t ∈ Set.Icc (0 : ℝ) 1) :
    0 ≤ scoreKernel a n t := by
  exact mul_nonneg (pow_nonneg ht.1 _) (pow_nonneg (by linarith [ht.2]) _)

theorem scoreKernel_pos (a n : ℕ) (t : ℝ) (ht : t ∈ Set.Ioo (0 : ℝ) 1) :
    0 < scoreKernel a n t := by
  exact mul_pos (pow_pos ht.1 _) (pow_pos (by linarith [ht.2]) _)

theorem scoreLower_pos (a n : ℕ) (p : ℝ) (hp : p ∈ Set.Ioo (0 : ℝ) 1) :
    0 < scoreLower a n p := by
  apply intervalIntegral.integral_pos hp.1 (scoreKernel_continuous a n).continuousOn
  · intro t ht
    exact scoreKernel_nonneg a n t ⟨le_of_lt ht.1, le_trans ht.2 (le_of_lt hp.2)⟩
  · refine ⟨p / 2, ⟨by linarith [hp.1], by linarith [hp.1]⟩, ?_⟩
    exact scoreKernel_pos a n _ ⟨by linarith [hp.1], by linarith [hp.2]⟩

theorem scoreUpper_pos (a n : ℕ) (p : ℝ) (hp : p ∈ Set.Ioo (0 : ℝ) 1) :
    0 < scoreUpper a n p := by
  apply intervalIntegral.integral_pos hp.2 (scoreKernel_continuous a n).continuousOn
  · intro t ht
    exact scoreKernel_nonneg a n t ⟨by linarith [ht.1, hp.1], ht.2⟩
  · refine ⟨(p + 1) / 2, ⟨by linarith [hp.2], by linarith [hp.2]⟩, ?_⟩
    exact scoreKernel_pos a n _ ⟨by linarith [hp.1], by linarith [hp.2]⟩

theorem scoreLower_eq_incompleteBeta (a n : ℕ) (p : ℝ) :
    scoreLower a n p = incompleteBeta (a + 1) (n - a + 1) p := by
  simp only [scoreLower, incompleteBeta, betaKernel, scoreKernel, Nat.add_sub_cancel]

theorem scoreUpper_eq_total_sub (a n : ℕ) (p : ℝ) :
    scoreUpper a n p = scoreLower a n 1 - scoreLower a n p := by
  have h := intervalIntegral.integral_add_adjacent_intervals (μ := MeasureTheory.volume)
    ((scoreKernel_continuous a n).intervalIntegrable 0 p)
    ((scoreKernel_continuous a n).intervalIntegrable p 1)
  change scoreLower a n p + scoreUpper a n p = scoreLower a n 1 at h
  linarith

theorem integratedScore_pos (a n : ℕ) (u v : ℝ)
    (hu : u ∈ Set.Ioo (0 : ℝ) 1) (hv : v ∈ Set.Ioo (0 : ℝ) 1) :
    0 < integratedScore a n u v := by
  exact div_pos (scoreUpper_pos a n u hu) (scoreLower_pos a n v hv)

/-- Both normalized tails use the same positive normalizer, which cancels. -/
theorem integratedScore_eq_regularized (a n : ℕ) (u v : ℝ)
    (hv : v ∈ Set.Ioo (0 : ℝ) 1) :
    integratedScore a n u v =
      (1 - regularizedIncompleteBeta (a + 1) (n - a + 1) u) /
        regularizedIncompleteBeta (a + 1) (n - a + 1) v := by
  have hB := incompleteBeta_one_pos (a + 1) (n - a + 1) (by omega) (by omega)
  have hD := scoreLower_pos a n v hv
  rw [scoreLower_eq_incompleteBeta] at hD
  unfold integratedScore
  rw [scoreUpper_eq_total_sub]
  simp only [scoreLower_eq_incompleteBeta, regularizedIncompleteBeta]
  field_simp

/-- Production's integer-shape tail ratio, with posterior support n+1. -/
theorem integratedScore_eq_finite_tails (a n : ℕ) (ha : a ≤ n) (u v : ℝ)
    (hu : u ∈ Set.Ioo (0 : ℝ) 1) (hv : v ∈ Set.Ioo (0 : ℝ) 1) :
    integratedScore a n u v =
      (∑ k ∈ Finset.Icc 0 a,
        (Nat.choose (n + 1) k : ℝ) * u ^ k * (1 - u) ^ (n + 1 - k)) /
      (∑ k ∈ Finset.Icc (a + 1) (n + 1),
        (Nat.choose (n + 1) k : ℝ) * v ^ k * (1 - v) ^ (n + 1 - k)) := by
  rw [integratedScore_eq_regularized a n u v hv,
    (posterior_regularizedIncompleteBeta_tails a n ha u hu.1.le hu.2.le).2,
    (posterior_regularizedIncompleteBeta_tails a n ha v hv.1.le hv.2.le).1]

theorem score_structural_endpoints (a n : ℕ) :
    scoreUpper a n 1 = 0 ∧ scoreLower a n 0 = 0 := by
  simp [scoreUpper, scoreLower]

theorem scoreLower_total_pos (a n : ℕ) : 0 < scoreLower a n 1 := by
  rw [scoreLower_eq_incompleteBeta]
  exact incompleteBeta_one_pos _ _ (by omega) (by omega)

theorem scoreLower_pos_upto_one (a n : ℕ) (p : ℝ)
    (hp0 : 0 < p) (hp1 : p ≤ 1) : 0 < scoreLower a n p := by
  by_cases h : p < 1
  · exact scoreLower_pos a n p ⟨hp0, h⟩
  · have : p = 1 := by linarith
    subst p
    exact scoreLower_total_pos a n

theorem scoreUpper_pos_from_zero (a n : ℕ) (p : ℝ)
    (hp0 : 0 ≤ p) (hp1 : p < 1) : 0 < scoreUpper a n p := by
  by_cases h : 0 < p
  · exact scoreUpper_pos a n p ⟨h, hp1⟩
  · have : p = 0 := by linarith
    subst p
    simpa [scoreUpper_eq_total_sub, scoreLower] using scoreLower_total_pos a n

/-- The full-interval/full-interval boundary is a finite neutral score. -/
theorem integratedScore_total_total (a n : ℕ) : integratedScore a n 0 1 = 1 := by
  unfold integratedScore
  rw [scoreUpper_eq_total_sub]
  simp only [scoreLower, intervalIntegral.integral_same, sub_zero]
  exact div_self (ne_of_gt (scoreLower_total_pos a n))

/-- Increasing the upper cutoff decreases the numerator; no differentiability
or numeric approximation is assumed. -/
theorem scoreUpper_antitone (a n : ℕ) (u v : ℝ)
    (hu : 0 ≤ u) (huv : u ≤ v) (hv : v ≤ 1) :
    scoreUpper a n v ≤ scoreUpper a n u := by
  have h := intervalIntegral.integral_add_adjacent_intervals (μ := MeasureTheory.volume)
    ((scoreKernel_continuous a n).intervalIntegrable u v)
    ((scoreKernel_continuous a n).intervalIntegrable v 1)
  have hnonneg : 0 ≤ ∫ t in u..v, scoreKernel a n t := by
    apply intervalIntegral.integral_nonneg huv
    intro t ht
    exact scoreKernel_nonneg a n t ⟨le_trans hu ht.1, le_trans ht.2 hv⟩
  change (∫ t in u..v, scoreKernel a n t) + scoreUpper a n v = scoreUpper a n u at h
  linarith

theorem integratedScore_antitone (a n : ℕ) (u v p : ℝ)
    (hu : 0 ≤ u) (huv : u ≤ v) (hv : v ≤ 1)
    (hp : p ∈ Set.Ioo (0 : ℝ) 1) :
    integratedScore a n v p ≤ integratedScore a n u p := by
  exact div_le_div_of_nonneg_right (scoreUpper_antitone a n u v hu huv hv)
    (scoreLower_pos a n p hp).le

end CarfProofs.Projects.PS4LR
