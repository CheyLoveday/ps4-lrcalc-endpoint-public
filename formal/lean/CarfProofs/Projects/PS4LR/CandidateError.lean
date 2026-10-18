import CarfProofs.Projects.PS4LR.RootCertificate

namespace CarfProofs.Projects.PS4LR

/-- The exact rational endpoint maximum reported by the certificate layer. -/
def candidateErrorBound (c lo hi : ℚ) : ℚ :=
  max |c - lo| |c - hi|

/-- A candidate's distance to a point in a closed interval is bounded by its
distance to one of the interval endpoints. -/
theorem abs_sub_le_max_endpoint
    {c lo q hi : ℝ}
    (hloq : lo ≤ q)
    (hqhi : q ≤ hi) :
    |c - q| ≤ max |c - lo| |c - hi| := by
  rcases le_total c q with hcq | hqc
  · rw [abs_of_nonpos (sub_nonpos.mpr hcq)]
    calc
      -(c - q) = q - c := by ring
      _ ≤ hi - c := sub_le_sub_right hqhi c
      _ ≤ |hi - c| := le_abs_self _
      _ = |c - hi| := abs_sub_comm hi c
      _ ≤ max |c - lo| |c - hi| := le_max_right _ _
  · rw [abs_of_nonneg (sub_nonneg.mpr hqc)]
    calc
      c - q ≤ c - lo := sub_le_sub_left hloq c
      _ ≤ |c - lo| := le_abs_self _
      _ ≤ max |c - lo| |c - hi| := le_max_left _ _

/-- An accepted rational root bracket yields a unique admissible root and an
exact rational upper bound for the distance from any rational candidate. -/
theorem rootBracketCheck_candidate_error_sound
    (n x N₁ N₂ c lo hi : ℚ)
    (accepted : rootBracketCheck n x N₁ N₂ lo hi = true) :
    ∃ q ∈ Set.Icc (lo : ℝ) (hi : ℝ),
      Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) q = 0 ∧
      (∀ p ∈ Set.Ioo (0 : ℝ) 1,
        Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) p = 0 → p = q) ∧
      ORR ((n : ℝ) * q) ((n : ℝ) * (1 - q))
        ((N₁ : ℝ) - (n : ℝ) * q)
        ((N₂ : ℝ) - (n : ℝ) + (n : ℝ) * q) = (x : ℝ) ∧
      |(c : ℝ) - q| ≤ (candidateErrorBound c lo hi : ℝ) := by
  obtain ⟨q, hq, hroot, hunique, hor⟩ := rootBracketCheck_sound n x N₁ N₂ lo hi accepted
  refine ⟨q, hq, hroot, hunique, hor, ?_⟩
  have hbound := abs_sub_le_max_endpoint (c := (c : ℝ)) hq.1 hq.2
  simpa only [candidateErrorBound, Rat.cast_max, Rat.cast_abs, Rat.cast_sub] using hbound

end CarfProofs.Projects.PS4LR
