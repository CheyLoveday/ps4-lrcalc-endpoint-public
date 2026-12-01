import CarfProofs.Projects.PS4LR.CandidateError

open CarfProofs.Projects.PS4LR

set_option format.width 10000

#print candidateErrorBound
#check @abs_sub_le_max_endpoint
#check @rootBracketCheck_candidate_error_sound
#print axioms CarfProofs.Projects.PS4LR.abs_sub_le_max_endpoint
#print axioms CarfProofs.Projects.PS4LR.rootBracketCheck_candidate_error_sound

-- Elaboration checks use the exact frozen proposition, including its implicit
-- binders, conjunctions, rational coercions and accepted-bracket hypothesis.
example {c lo q hi : ℝ} (hloq : lo ≤ q) (hqhi : q ≤ hi) :
    |c - q| ≤ max |c - lo| |c - hi| :=
  abs_sub_le_max_endpoint hloq hqhi

example (n x N₁ N₂ c lo hi : ℚ)
    (accepted : rootBracketCheck n x N₁ N₂ lo hi = true) :
    ∃ q ∈ Set.Icc (lo : ℝ) (hi : ℝ),
      Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) q = 0 ∧
      (∀ p ∈ Set.Ioo (0 : ℝ) 1,
        Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) p = 0 → p = q) ∧
      ORR ((n : ℝ) * q) ((n : ℝ) * (1 - q))
        ((N₁ : ℝ) - (n : ℝ) * q)
        ((N₂ : ℝ) - (n : ℝ) + (n : ℝ) * q) = (x : ℝ) ∧
      |(c : ℝ) - q| ≤ (candidateErrorBound c lo hi : ℝ) :=
  rootBracketCheck_candidate_error_sound n x N₁ N₂ c lo hi accepted
