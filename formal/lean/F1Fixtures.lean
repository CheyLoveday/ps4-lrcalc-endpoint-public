import CarfProofs.Projects.PS4LR.CandidateError

open CarfProofs.Projects.PS4LR

-- Candidate below, inside and above the interval; both candidate endpoints;
-- roots at both endpoints; and a singleton interval.
example : |(-2 : ℝ) - 1| ≤ max |(-2 : ℝ) - 0| |(-2 : ℝ) - 2| :=
  abs_sub_le_max_endpoint (by norm_num) (by norm_num)
example : |(1 : ℝ) - (1 / 2)| ≤ max |(1 : ℝ) - 0| |(1 : ℝ) - 2| :=
  abs_sub_le_max_endpoint (by norm_num) (by norm_num)
example : |(3 : ℝ) - 1| ≤ max |(3 : ℝ) - 0| |(3 : ℝ) - 2| :=
  abs_sub_le_max_endpoint (by norm_num) (by norm_num)
example : |(0 : ℝ) - 1| ≤ max |(0 : ℝ) - 0| |(0 : ℝ) - 2| :=
  abs_sub_le_max_endpoint (by norm_num) (by norm_num)
example : |(2 : ℝ) - 1| ≤ max |(2 : ℝ) - 0| |(2 : ℝ) - 2| :=
  abs_sub_le_max_endpoint (by norm_num) (by norm_num)
example : |(1 : ℝ) - 0| ≤ max |(1 : ℝ) - 0| |(1 : ℝ) - 2| :=
  abs_sub_le_max_endpoint (by norm_num) (by norm_num)
example : |(1 : ℝ) - 2| ≤ max |(1 : ℝ) - 0| |(1 : ℝ) - 2| :=
  abs_sub_le_max_endpoint (by norm_num) (by norm_num)
example : |(4 : ℝ) - 1| ≤ max |(4 : ℝ) - 1| |(4 : ℝ) - 1| :=
  abs_sub_le_max_endpoint (by norm_num) (by norm_num)

-- A concrete accepted singleton bracket; retain the root and OR conclusions.
example : ∃ q ∈ Set.Icc (1 / 2 : ℝ) (1 / 2 : ℝ),
    Q 1 2 1 (3 / 2) q = 0 ∧
    (∀ p ∈ Set.Ioo (0 : ℝ) 1, Q 1 2 1 (3 / 2) p = 0 → p = q) ∧
    ORR (1 * q) (1 * (1 - q)) (1 - 1 * q) (3 / 2 - 1 + 1 * q) = 2 ∧
    |(0 : ℝ) - q| ≤ (candidateErrorBound 0 (1 / 2) (1 / 2) : ℝ) := by
  simpa only [Rat.cast_div, Rat.cast_ofNat, Rat.cast_zero, Rat.cast_one] using
    (rootBracketCheck_candidate_error_sound 1 2 1 (3 / 2) 0 (1 / 2) (1 / 2)
      (by norm_num [rootBracketCheck, rootBracketCondition, QR]))

example : rootBracketCheck 1 2 1 (3 / 2) (1 / 2) (1 / 2) = true := by
  norm_num [rootBracketCheck, rootBracketCondition, QR]
example : rootBracketCheck 1 2 1 (3 / 2) 0 (1 / 2) = false := by
  norm_num [rootBracketCheck, rootBracketCondition, QR]
example : rootBracketCheck 1 2 1 (3 / 2) (3 / 4) (1 / 4) = false := by
  norm_num [rootBracketCheck, rootBracketCondition, QR]
example : rootBracketCheck 1 1 1 (3 / 2) (1 / 2) (1 / 2) = false := by
  norm_num [rootBracketCheck, rootBracketCondition, QR]
