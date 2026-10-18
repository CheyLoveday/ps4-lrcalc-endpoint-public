import Mathlib.Data.Rat.Lemmas

-- Convention: Unicode identifiers (π, p_plug, OR) are canonical for this
-- project. See docs/projects/ps4-lr-null-boundary.md.
namespace CarfProofs.Projects.PS4LR

def π (N₁ N : Rat) : Rat := N₁ / N

def p_plug (N₁ a N n : Rat) : Rat := (N₁ - a) / (N - n)

def p_plug_x (x N₁ N₂ n a : Rat) : Rat :=
  x * (N₁ - a) / (x * (N₁ - a) + N₂ - n + a)

def OR (a b c d : Rat) : Rat := (a * d) / (b * c)

end CarfProofs.Projects.PS4LR
