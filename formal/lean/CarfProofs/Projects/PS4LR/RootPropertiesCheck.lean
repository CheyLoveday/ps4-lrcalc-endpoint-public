import CarfProofs.Projects.PS4LR.RootProperties

namespace CarfProofs.Projects.PS4LR

/-
These examples are regression guards for the exported root-properties API.
They ensure downstream files can import and apply the theorems with concrete
parameters, not just that `RootProperties.lean` type-checks internally.
-/

example : ∃ p ∈ Set.Ioo (0 : ℝ) 1, Q 50 2 5000 5000 p = 0 := by
  apply root_exists_in_unit_interval
  · norm_num
  · norm_num
  · norm_num

example (p₁ p₂ : ℝ)
    (hp₁_mem : p₁ ∈ Set.Ioo (0 : ℝ) 1)
    (hp₂_mem : p₂ ∈ Set.Ioo (0 : ℝ) 1)
    (hp₁_root : Q 50 2 5000 5000 p₁ = 0)
    (hp₂_root : Q 50 2 5000 5000 p₂ = 0) :
    p₁ = p₂ := by
  apply root_unique_in_unit_interval (n := 50) (x := 2) (N₁ := 5000) (N₂ := 5000)
  · norm_num
  · norm_num
  · norm_num
  · norm_num
  · exact hp₁_mem
  · exact hp₂_mem
  · exact hp₁_root
  · exact hp₂_root

example (p₁ p₂ : ℝ)
    (hp₁_mem : p₁ ∈ Set.Ioo (0 : ℝ) 1)
    (hp₁_root : Q 50 2 5000 5000 p₁ = 0)
    (hp₂_root : Q 50 2 5000 5000 p₂ = 0)
    (hne : p₁ ≠ p₂) :
    1 < p₂ := by
  apply root_other_gt_one (n := 50) (x := 2) (N₁ := 5000) (N₂ := 5000)
  · norm_num
  · norm_num
  · norm_num
  · norm_num
  · exact hp₁_mem
  · exact hp₁_root
  · exact hp₂_root
  · exact hne

example (p₁ p₂ : ℝ)
    (hp₁_mem : p₁ ∈ Set.Ioo (0 : ℝ) 1)
    (hp₁_root : Q 50 2 5000 5000 p₁ = 0)
    (hp₂_root : Q 50 2 5000 5000 p₂ = 0)
    (hne : p₁ ≠ p₂) :
    p₁ < p₂ := by
  apply root_in_unit_is_smaller (n := 50) (x := 2) (N₁ := 5000) (N₂ := 5000)
  · norm_num
  · norm_num
  · norm_num
  · norm_num
  · exact hp₁_mem
  · exact hp₁_root
  · exact hp₂_root
  · exact hne

end CarfProofs.Projects.PS4LR
