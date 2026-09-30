import CarfProofs.Projects.PS4LR.Definitions
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring

namespace CarfProofs.Projects.PS4LR

theorem mixed_table_or_eq_x
    (x n c d : Rat)
    (hn : n ≠ 0)
    (hc : c ≠ 0)
    (hd : d ≠ 0)
    (hden : x * c + d ≠ 0) :
    OR
        (n * (x * c / (x * c + d)))
        (n * (d / (x * c + d)))
        c
        d = x := by
  unfold OR
  field_simp [hn, hc, hd, hden]

end CarfProofs.Projects.PS4LR
