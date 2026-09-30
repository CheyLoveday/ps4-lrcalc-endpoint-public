/-
  Real-valued restatement of the fixed-boundary quadratic equivalence,
  and cell positivity at any admissible root.

  `fixed_boundary_quadratic` (FixedBoundary.lean) is stated over ℚ, but
  the fixed target cutoff is the real root of `Q` delivered by the
  intermediate value theorem (RootProperties.lean), and that root is
  generically irrational. This file makes the composite claim "the fixed
  target cutoff is the unique probability root of the expected-table
  odds-ratio equation" fully kernel-checked over ℝ:

  1. `OR_cast` embeds the ℚ odds-ratio definition into ℝ, so the two
     fields are bridged by a compiled lemma rather than a comment.
  2. `fixed_boundary_quadratic_real` restates OR = x ⟺ Q(p) = 0 over ℝ.
  3. `Q_eq_cell_form` factors Q through the expected-table noncarrier
     cells: Q(p) = x·(N₁ - np)·(1 - p) - p·(N₂ - n + np).
  4. `root_cells_pos` shows both noncarrier cells are strictly positive
     at any root in (0, 1) whenever the study contains at least one
     noncarrier (N₁ + N₂ - n > 0). Without that hypothesis the claim
     fails: N₁ = N₂ = 100, n = 200, x = 2 has root p = 1/2 with a zero
     noncarrier-case cell.
  5. `root_expected_table_or` concludes that the expected table anchored
     at the admissible root has odds ratio exactly x with nonzero cells.
-/
import CarfProofs.Projects.PS4LR.Definitions
import CarfProofs.Projects.PS4LR.RootProperties
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Linarith

namespace CarfProofs.Projects.PS4LR

/-- Real-valued odds ratio of a 2×2 table (same cell convention as `OR`). -/
noncomputable def ORR (a b c d : ℝ) : ℝ := (a * d) / (b * c)

/-- The ℚ odds ratio embeds into the ℝ odds ratio: the two definitions
agree under the canonical coercion, so results proved over either field
speak about the same table quantity. -/
theorem OR_cast (a b c d : ℚ) :
    ((OR a b c d : ℚ) : ℝ) = ORR (a : ℝ) (b : ℝ) (c : ℝ) (d : ℝ) := by
  unfold OR ORR
  push_cast
  rfl

/-- Real-valued restatement of `fixed_boundary_quadratic`: for nonzero
denominator cells, the expected-table odds ratio equals `x` iff `p` is a
root of the fixed-boundary quadratic `Q`. -/
theorem fixed_boundary_quadratic_real
    (x N₁ N₂ n p : ℝ)
    (hn : n ≠ 0)
    (hp : 1 - p ≠ 0)
    (hc : N₁ - n * p ≠ 0) :
    ORR (n * p) (n * (1 - p)) (N₁ - n * p) (N₂ - n + n * p) = x ↔
      Q n x N₁ N₂ p = 0 := by
  unfold ORR Q
  constructor <;> intro h
  · field_simp [hn, hp, hc] at h
    ring_nf at h ⊢
    linarith
  · field_simp [hn, hp, hc]
    ring_nf
    ring_nf at h
    linarith

/-- The fixed-boundary quadratic factors through the expected-table
noncarrier cells: Q(p) = x·(N₁ - np)·(1 - p) - p·(N₂ - n + np). -/
theorem Q_eq_cell_form (n x N₁ N₂ p : ℝ) :
    Q n x N₁ N₂ p =
      x * (N₁ - n * p) * (1 - p) - p * (N₂ - n + n * p) := by
  unfold Q
  ring

/-- At any root of Q in (0, 1) with x > 0, if the study contains at least
one noncarrier (N₁ + N₂ - n > 0) then both noncarrier cells of the
expected table anchored at the root are strictly positive. -/
theorem root_cells_pos (n x N₁ N₂ p : ℝ)
    (hx : 0 < x)
    (hcar : 0 < N₁ + N₂ - n)
    (hp_mem : p ∈ Set.Ioo (0 : ℝ) 1)
    (hroot : Q n x N₁ N₂ p = 0) :
    0 < N₁ - n * p ∧ 0 < N₂ - n + n * p := by
  obtain ⟨hp0, hp1⟩ := hp_mem
  have hp1' : 0 < 1 - p := by linarith
  have hkey : x * (N₁ - n * p) * (1 - p) = p * (N₂ - n + n * p) := by
    have h := Q_eq_cell_form n x N₁ N₂ p
    rw [hroot] at h
    linarith
  -- The noncarrier total splits across the two cells:
  -- N₁ + N₂ - n = (N₁ - np) + (N₂ - n + np).
  have hxp : 0 < x * (1 - p) := mul_pos hx hp1'
  have hc : 0 < N₁ - n * p := by
    by_contra hcle
    rw [not_lt] at hcle
    have hdle : N₂ - n + n * p ≤ 0 := by
      nlinarith [hkey, hxp, hp0, hcle]
    linarith
  refine ⟨hc, ?_⟩
  have hleft : 0 < x * (N₁ - n * p) * (1 - p) :=
    mul_pos (mul_pos hx hc) hp1'
  nlinarith [hkey, hleft, hp0]

/-- **Compiled composite.** The expected table anchored at any root of Q
in (0, 1) has odds ratio exactly x, with every cell nonzero, whenever
x > 0, n > 0, and the study contains at least one noncarrier. Together
with `root_exists_in_unit_interval` and `root_unique_in_unit_interval`
this discharges, inside the kernel, the sentence "the fixed target
cutoff is the unique probability root of the expected-table odds-ratio
equation". -/
theorem root_expected_table_or (n x N₁ N₂ p : ℝ)
    (hx : 0 < x)
    (hn : 0 < n)
    (hcar : 0 < N₁ + N₂ - n)
    (hp_mem : p ∈ Set.Ioo (0 : ℝ) 1)
    (hroot : Q n x N₁ N₂ p = 0) :
    ORR (n * p) (n * (1 - p)) (N₁ - n * p) (N₂ - n + n * p) = x := by
  obtain ⟨hc, _⟩ := root_cells_pos n x N₁ N₂ p hx hcar hp_mem hroot
  obtain ⟨hp0, hp1⟩ := hp_mem
  exact (fixed_boundary_quadratic_real x N₁ N₂ n p (ne_of_gt hn)
    (by linarith) (ne_of_gt hc)).mpr hroot

end CarfProofs.Projects.PS4LR
