import CoverageExtension.EvidenceTiers
import CoverageExtension.IntegratedScore

namespace CarfProofs.Projects.PS4LR

/-- Availability and limiting values are separate from an ordinary numeric tier. -/
inductive ScoreValue where
  | finite (s : ℝ) (positive : 0 < s)
  | zeroLimit
  | infiniteLimit
  | unavailable

/-- Finite-LR route: only a finite positive score is eligible. -/
noncomputable def finiteScoreRank : ScoreValue → Option ℤ
  | .finite s _ => some (scoreTier s)
  | _ => none

/-- Log/EP route: defined zero/infinite limits have extreme ranks. -/
noncomputable def extendedScoreRank : ScoreValue → Option ℤ
  | .finite s _ => some (signedTier (evidencePoints s))
  | .zeroLimit => some (-4)
  | .infiniteLimit => some 4
  | .unavailable => none

def pairedScoreable (i f : Option ℤ) : Prop := i.isSome ∧ f.isSome

instance (i f : Option ℤ) : Decidable (pairedScoreable i f) := by
  unfold pairedScoreable
  infer_instance

theorem finite_routes_agree (s : ℝ) (hs : 0 < s) :
    finiteScoreRank (.finite s hs) = extendedScoreRank (.finite s hs) := by
  simp only [finiteScoreRank, extendedScoreRank, scoreTier_eq_signedTier s hs]

theorem unavailable_not_neutral :
    extendedScoreRank .unavailable ≠ extendedScoreRank (.finite 1 zero_lt_one) ∧
    ¬ pairedScoreable (extendedScoreRank .unavailable) (some 0) := by
  simp [extendedScoreRank, pairedScoreable]

theorem limiting_route_policy :
    finiteScoreRank .zeroLimit = none ∧ finiteScoreRank .infiniteLimit = none ∧
    extendedScoreRank .zeroLimit = some (-4) ∧ extendedScoreRank .infiniteLimit = some 4 := by
  simp [finiteScoreRank, extendedScoreRank]

/-- A positive lower integral and an upper cutoff of one give a defined zero
score. No logarithm of that zero is used in a finite-score theorem. -/
theorem integratedScore_zero_limit (a n : ℕ) (v : ℝ) :
    integratedScore a n 1 v = 0 := by simp [integratedScore, scoreUpper]

/-- Classification uses integral signs before any division or logarithm. -/
noncomputable def integralScoreValue (a n : ℕ) (u v : ℝ) : ScoreValue :=
  if hD : 0 < scoreLower a n v then
    if hU : 0 < scoreUpper a n u then
      .finite (integratedScore a n u v) (div_pos hU hD)
    else if scoreUpper a n u = 0 then .zeroLimit else .unavailable
  else if scoreLower a n v = 0 ∧ 0 < scoreUpper a n u then .infiniteLimit
  else .unavailable

theorem interior_score_state (a n : ℕ) (u v : ℝ)
    (hu0 : 0 ≤ u) (hu1 : u < 1) (hv0 : 0 < v) (hv1 : v ≤ 1) :
    integralScoreValue a n u v = .finite (integratedScore a n u v)
      (div_pos (scoreUpper_pos_from_zero a n u hu0 hu1)
        (scoreLower_pos_upto_one a n v hv0 hv1)) := by
  simp [integralScoreValue, scoreLower_pos_upto_one a n v hv0 hv1,
    scoreUpper_pos_from_zero a n u hu0 hu1]

theorem zero_limit_score_state (a n : ℕ) (v : ℝ) (hv0 : 0 < v) (hv1 : v ≤ 1) :
    integralScoreValue a n 1 v = .zeroLimit := by
  simp [integralScoreValue, scoreLower_pos_upto_one a n v hv0 hv1, scoreUpper]

theorem infinite_limit_score_state (a n : ℕ) (u : ℝ) (hu0 : 0 ≤ u) (hu1 : u < 1) :
    integralScoreValue a n u 0 = .infiniteLimit := by
  simp [integralScoreValue, scoreLower, scoreUpper_pos_from_zero a n u hu0 hu1]

theorem double_zero_unavailable (a n : ℕ) : integralScoreValue a n 1 0 = .unavailable := by
  simp [integralScoreValue, scoreLower, scoreUpper]

end CarfProofs.Projects.PS4LR
