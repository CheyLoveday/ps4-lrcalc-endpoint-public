import CarfProofs.Projects.PS4LR.FixedBoundaryReal
import Mathlib.Tactic.NormNum

namespace CarfProofs.Projects.PS4LR

/-- The fixed quadratic evaluated with exact rational arithmetic. -/
def QR (n x N₁ N₂ p : ℚ) : ℚ :=
  n * (x - 1) * p ^ 2 - (x * (N₁ + n) + N₂ - n) * p + x * N₁

/-- An exact sign bracket on the positive-study, x > 1 domain. -/
def rootBracketCondition (n x N₁ N₂ lo hi : ℚ) : Prop :=
  1 < x ∧ 0 < n ∧ 0 < N₁ ∧ 0 < N₂ ∧ 0 < N₁ + N₂ - n ∧
  0 < lo ∧ lo ≤ hi ∧ hi < 1 ∧ 0 ≤ QR n x N₁ N₂ lo ∧ QR n x N₁ N₂ hi ≤ 0

instance (n x N₁ N₂ lo hi : ℚ) : Decidable (rootBracketCondition n x N₁ N₂ lo hi) := by
  unfold rootBracketCondition
  infer_instance

def rootBracketCheck (n x N₁ N₂ lo hi : ℚ) : Bool :=
  decide (rootBracketCondition n x N₁ N₂ lo hi)

theorem QR_cast (n x N₁ N₂ p : ℚ) :
    ((QR n x N₁ N₂ p : ℚ) : ℝ) =
      Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) (p : ℝ) := by
  unfold QR Q
  push_cast
  rfl

theorem rootBracketCheck_iff (n x N₁ N₂ lo hi : ℚ) :
    rootBracketCheck n x N₁ N₂ lo hi = true ↔
      rootBracketCondition n x N₁ N₂ lo hi := by
  simp only [rootBracketCheck, decide_eq_true_eq]

/-- Every accepted exact bracket contains the unique admissible real root;
the expected table at that root also has target odds ratio x. -/
theorem rootBracketCheck_sound (n x N₁ N₂ lo hi : ℚ)
    (accepted : rootBracketCheck n x N₁ N₂ lo hi = true) :
    ∃ q ∈ Set.Icc (lo : ℝ) (hi : ℝ),
      Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) q = 0 ∧
      (∀ p ∈ Set.Ioo (0 : ℝ) 1,
        Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) p = 0 → p = q) ∧
      ORR ((n : ℝ) * q) ((n : ℝ) * (1 - q))
        ((N₁ : ℝ) - (n : ℝ) * q) ((N₂ : ℝ) - (n : ℝ) + (n : ℝ) * q) = (x : ℝ) := by
  obtain ⟨hx, hn, hN₁, hN₂, hcar, hlo, horder, hhi, hleft, hright⟩ :=
    (rootBracketCheck_iff n x N₁ N₂ lo hi).mp accepted
  have hxR : (1 : ℝ) < (x : ℝ) := by exact_mod_cast hx
  have hnR : (0 : ℝ) < (n : ℝ) := by exact_mod_cast hn
  have hN₁R : (0 : ℝ) < (N₁ : ℝ) := by exact_mod_cast hN₁
  have hN₂R : (0 : ℝ) < (N₂ : ℝ) := by exact_mod_cast hN₂
  have hcarR : (0 : ℝ) < (N₁ : ℝ) + (N₂ : ℝ) - (n : ℝ) := by exact_mod_cast hcar
  have hloR : (0 : ℝ) < (lo : ℝ) := by exact_mod_cast hlo
  have horderR : (lo : ℝ) ≤ (hi : ℝ) := by exact_mod_cast horder
  have hhiR : (hi : ℝ) < (1 : ℝ) := by exact_mod_cast hhi
  have hleftR : (0 : ℝ) ≤ Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) (lo : ℝ) := by
    rw [← QR_cast]
    exact_mod_cast hleft
  have hrightR : Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) (hi : ℝ) ≤ (0 : ℝ) := by
    rw [← QR_cast]
    exact_mod_cast hright
  have hcont : ContinuousOn (Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ))
      (Set.Icc (lo : ℝ) (hi : ℝ)) :=
    (Q_continuous (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ)).continuousOn
  obtain ⟨q, hq, hroot⟩ :=
    (intermediate_value_Icc' horderR hcont) (show (0 : ℝ) ∈
      Set.Icc (Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) (hi : ℝ))
        (Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) (lo : ℝ)) from ⟨hrightR, hleftR⟩)
  have hq_mem : q ∈ Set.Ioo (0 : ℝ) 1 :=
    ⟨lt_of_lt_of_le hloR hq.1, lt_of_le_of_lt hq.2 hhiR⟩
  refine ⟨q, hq, hroot, ?_, ?_⟩
  · intro p hp hp_root
    exact root_unique_in_unit_interval (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ)
      hxR hnR hN₁R hN₂R p q hp hq_mem hp_root hroot
  · exact root_expected_table_or (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) q
      (lt_trans (by norm_num) hxR) hnR hcarR hq_mem hroot

end CarfProofs.Projects.PS4LR
