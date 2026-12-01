import Mathlib.Analysis.SpecialFunctions.Log.Basic
import Mathlib.Tactic

namespace CarfProofs.Projects.PS4LR

/-- Exact mathematical base; IEEE evaluation is a separate contract. -/
noncomputable def evidenceBase : ℝ := 52 / 25

noncomputable def evidencePoints (s : ℝ) : ℝ := Real.log s / Real.log evidenceBase

/-- Inclusive boundaries, strongest tier first, matching the finite EP policy. -/
noncomputable def signedTier (e : ℝ) : ℤ :=
  if 8 ≤ e then 4 else if e ≤ -8 then -4 else
  if 4 ≤ e then 3 else if e ≤ -4 then -3 else
  if 2 ≤ e then 2 else if e ≤ -2 then -2 else
  if 1 ≤ e then 1 else if e ≤ -1 then -1 else 0

/-- The corresponding exact LR powers and reciprocal boundaries. -/
noncomputable def scoreTier (s : ℝ) : ℤ :=
  if evidenceBase ^ 8 ≤ s then 4 else if s ≤ 1 / evidenceBase ^ 8 then -4 else
  if evidenceBase ^ 4 ≤ s then 3 else if s ≤ 1 / evidenceBase ^ 4 then -3 else
  if evidenceBase ^ 2 ≤ s then 2 else if s ≤ 1 / evidenceBase ^ 2 then -2 else
  if evidenceBase ^ 1 ≤ s then 1 else if s ≤ 1 / evidenceBase ^ 1 then -1 else 0

noncomputable def positiveTier (e : ℝ) : ℤ := max (signedTier e) 0

theorem evidenceBase_gt_one : 1 < evidenceBase := by norm_num [evidenceBase]

theorem evidenceBase_pos : 0 < evidenceBase := lt_trans zero_lt_one evidenceBase_gt_one

theorem evidenceBase_log_pos : 0 < Real.log evidenceBase := Real.log_pos evidenceBase_gt_one

theorem evidencePoints_pow (k : ℕ) : evidencePoints (evidenceBase ^ k) = k := by
  unfold evidencePoints
  rw [Real.log_pow]
  exact mul_div_cancel_right₀ _ (ne_of_gt evidenceBase_log_pos)

theorem evidencePoints_reciprocal_pow (k : ℕ) :
    evidencePoints (1 / evidenceBase ^ k) = -(k : ℝ) := by
  simp only [one_div, evidencePoints, Real.log_inv, Real.log_pow, neg_div]
  rw [mul_div_cancel_right₀ _ (ne_of_gt evidenceBase_log_pos)]

theorem evidencePoints_mono (s t : ℝ) (hs : 0 < s) (hst : s ≤ t) :
    evidencePoints s ≤ evidencePoints t := by
  exact div_le_div_of_nonneg_right (Real.log_le_log hs hst) evidenceBase_log_pos.le

theorem evidencePoints_threshold (s : ℝ) (hs : 0 < s) (k : ℕ) :
    ((k : ℝ) ≤ evidencePoints s ↔ evidenceBase ^ k ≤ s) ∧
    (evidencePoints s ≤ -(k : ℝ) ↔ s ≤ 1 / evidenceBase ^ k) := by
  have hk := evidencePoints_pow k
  have hr := evidencePoints_reciprocal_pow k
  have hpow := pow_pos evidenceBase_pos k
  constructor
  · rw [← hk]
    unfold evidencePoints
    rw [div_le_div_iff_of_pos_right evidenceBase_log_pos]
    exact Real.log_le_log_iff hpow hs
  · rw [← hr]
    unfold evidencePoints
    rw [div_le_div_iff_of_pos_right evidenceBase_log_pos]
    exact Real.log_le_log_iff hs (div_pos zero_lt_one hpow)

theorem scoreTier_eq_signedTier (s : ℝ) (hs : 0 < s) :
    scoreTier s = signedTier (evidencePoints s) := by
  have h8 := evidencePoints_threshold s hs 8
  have h4 := evidencePoints_threshold s hs 4
  have h2 := evidencePoints_threshold s hs 2
  have h1 := evidencePoints_threshold s hs 1
  norm_num only [Nat.cast_ofNat] at h8 h4 h2 h1
  unfold scoreTier signedTier
  simp only [h8.1, h8.2, h4.1, h4.2, h2.1, h2.2, h1.1, h1.2]

set_option maxHeartbeats 2000000 in
-- This proof enumerates combinations of all eight cutpoints on both sides;
-- the default elaboration budget is insufficient for those finite branches.
theorem signedTier_mono : Monotone signedTier := by
  intro e f hef
  unfold signedTier
  split_ifs <;> norm_num at * <;> linarith

theorem signedTier_bounds (e : ℝ) : -4 ≤ signedTier e ∧ signedTier e ≤ 4 := by
  unfold signedTier
  split_ifs <;> norm_num

theorem signedTier_boundaries :
    signedTier 1 = 1 ∧ signedTier 2 = 2 ∧ signedTier 4 = 3 ∧ signedTier 8 = 4 ∧
    signedTier (-1) = -1 ∧ signedTier (-2) = -2 ∧ signedTier (-4) = -3 ∧
    signedTier (-8) = -4 := by norm_num [signedTier]

theorem scoreTier_neutral : scoreTier 1 = 0 := by
  rw [scoreTier_eq_signedTier 1 zero_lt_one]
  norm_num [evidencePoints, signedTier]

theorem positiveTier_agrees_above_one (s : ℝ) (hs : 1 ≤ s) :
    positiveTier (evidencePoints s) = scoreTier s := by
  have hs0 : 0 < s := lt_of_lt_of_le zero_lt_one hs
  rw [scoreTier_eq_signedTier s hs0]
  unfold positiveTier
  apply max_eq_left
  have hm := signedTier_mono (evidencePoints_mono 1 s zero_lt_one hs)
  norm_num [evidencePoints, signedTier] at hm
  exact hm

theorem positiveTier_zero_below_one (s : ℝ) (hs : 0 < s) (hs1 : s ≤ 1) :
    positiveTier (evidencePoints s) = 0 := by
  unfold positiveTier
  apply max_eq_right
  have hm := signedTier_mono (evidencePoints_mono s 1 hs hs1)
  norm_num [evidencePoints, signedTier] at hm
  exact hm

end CarfProofs.Projects.PS4LR
