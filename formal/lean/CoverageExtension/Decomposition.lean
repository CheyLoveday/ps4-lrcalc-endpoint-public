import CoverageExtension.IntegratedScore
import CoverageExtension.EvidenceTiers

namespace CarfProofs.Projects.PS4LR

/-- The finite real score separates into a numerator and denominator log. -/
theorem evidencePoints_ratio (u v : ℝ) (hu : 0 < u) (hv : 0 < v) :
    evidencePoints (u / v) =
      (Real.log u - Real.log v) / Real.log evidenceBase := by
  unfold evidencePoints
  rw [Real.log_div (ne_of_gt hu) (ne_of_gt hv)]

/-- Both S6 component invariances, plus total telescoping. -/
theorem evidencePoints_decomposition (ui uf vi vf : ℝ)
    (hui : 0 < ui) (huf : 0 < uf) (hvi : 0 < vi) (hvf : 0 < vf) :
    evidencePoints (ui / vf) - evidencePoints (uf / vf) =
      evidencePoints (ui / vi) - evidencePoints (uf / vi) ∧
    evidencePoints (ui / vi) - evidencePoints (ui / vf) =
      evidencePoints (uf / vi) - evidencePoints (uf / vf) ∧
    evidencePoints (ui / vi) - evidencePoints (uf / vf) =
      (evidencePoints (ui / vf) - evidencePoints (uf / vf)) +
      (evidencePoints (ui / vi) - evidencePoints (ui / vf)) := by
  simp only [evidencePoints_ratio ui vi hui hvi, evidencePoints_ratio ui vf hui hvf,
    evidencePoints_ratio uf vi huf hvi, evidencePoints_ratio uf vf huf hvf]
  constructor
  · ring
  constructor <;> ring

/-- Concrete instantiation with the manuscript's four integrated scores. -/
theorem integratedScore_decomposition (a n : ℕ) (ui uf vi vf : ℝ)
    (hui : ui ∈ Set.Ioo (0 : ℝ) 1) (huf : uf ∈ Set.Ioo (0 : ℝ) 1)
    (hvi : vi ∈ Set.Ioo (0 : ℝ) 1) (hvf : vf ∈ Set.Ioo (0 : ℝ) 1) :
    evidencePoints (integratedScore a n ui vf) - evidencePoints (integratedScore a n uf vf) =
      evidencePoints (integratedScore a n ui vi) - evidencePoints (integratedScore a n uf vi) ∧
    evidencePoints (integratedScore a n ui vi) - evidencePoints (integratedScore a n ui vf) =
      evidencePoints (integratedScore a n uf vi) - evidencePoints (integratedScore a n uf vf) ∧
    evidencePoints (integratedScore a n ui vi) - evidencePoints (integratedScore a n uf vf) =
      (evidencePoints (integratedScore a n ui vf) - evidencePoints (integratedScore a n uf vf)) +
      (evidencePoints (integratedScore a n ui vi) -
        evidencePoints (integratedScore a n ui vf)) := by
  exact evidencePoints_decomposition _ _ _ _ (scoreUpper_pos a n ui hui)
    (scoreUpper_pos a n uf huf) (scoreLower_pos a n vi hvi) (scoreLower_pos a n vf hvf)

end CarfProofs.Projects.PS4LR
