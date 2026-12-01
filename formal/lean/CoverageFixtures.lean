-- Generated from formal/spec/coverage_certificate_cases_20261030.json.
-- Qualification only; every fixed case is retained, including refusals.
import CoverageExtension
open CarfProofs.Projects.PS4LR

-- neutral-singleton
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 1 2 ((2 : ℚ) / 1) ((3 : ℚ) / 2) ((2 : ℚ) / 1) ((1 : ℚ) / 2) ((1 : ℚ) / 2) ((1 : ℚ) / 2) ((1 : ℚ) / 1) ((1 : ℚ) / 1) = .certified (0) := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
-- neutral-bracket
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 1 2 ((2 : ℚ) / 1) ((3 : ℚ) / 2) ((2 : ℚ) / 1) ((499 : ℚ) / 1000) ((501 : ℚ) / 1000) ((1 : ℚ) / 2) ((249250001 : ℚ) / 250000000) ((250749999 : ℚ) / 250000000) = .certified (0) := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
-- positive-inclusive-exact-tie
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 1 1 ((2 : ℚ) / 1) ((1146 : ℚ) / 677) ((312 : ℚ) / 677) ((573 : ℚ) / 677) ((573 : ℚ) / 677) ((250 : ℚ) / 677) ((52 : ℚ) / 25) ((52 : ℚ) / 25) = .certified (1) := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : ((52 : ℚ) / 25) = ((52 : ℚ) / 25) ∧ ((52 : ℚ) / 25) = ((52 : ℚ) / 25) := by norm_num
-- positive-threshold-straddle
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 1 1 ((2 : ℚ) / 1) ((1146 : ℚ) / 677) ((312 : ℚ) / 677) ((5729323 : ℚ) / 6770000) ((5730677 : ℚ) / 6770000) ((250 : ℚ) / 677) ((12992241121671 : ℚ) / 6250000000000) ((13007757961671 : ℚ) / 6250000000000) = .unresolved := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
-- negative-inclusive-exact-tie
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 1 1 ((2 : ℚ) / 1) ((366 : ℚ) / 233) ((150 : ℚ) / 233) ((183 : ℚ) / 233) ((183 : ℚ) / 233) ((208 : ℚ) / 233) ((25 : ℚ) / 52) ((25 : ℚ) / 52) = .certified (-1) := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : ((25 : ℚ) / 52) = ((25 : ℚ) / 52) ∧ ((25 : ℚ) / 52) = ((25 : ℚ) / 52) := by norm_num
-- low-tail-extreme
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 0 8 ((2 : ℚ) / 1) ((8991 : ℚ) / 1000) ((1 : ℚ) / 100) ((999 : ℚ) / 1000) ((999 : ℚ) / 1000) ((1 : ℚ) / 2) ((1 : ℚ) / 998046875000000000000000000) ((1 : ℚ) / 998046875000000000000000000) = .certified (-4) := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
-- high-tail-extreme
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 8 8 ((2 : ℚ) / 1) ((9 : ℚ) / 1000) ((999 : ℚ) / 100) ((1 : ℚ) / 1000) ((1 : ℚ) / 1000) ((1 : ℚ) / 2) ((999999999999999999999999999 : ℚ) / 1953125000000000000000000) ((999999999999999999999999999 : ℚ) / 1953125000000000000000000) = .certified (4) := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
-- zero-carrier-allocation
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 0 4 ((2 : ℚ) / 1) ((5 : ℚ) / 3) ((4 : ℚ) / 1) ((1 : ℚ) / 3) ((1 : ℚ) / 3) ((1 : ℚ) / 2) ((1024 : ℚ) / 7533) ((1024 : ℚ) / 7533) = .certified (-2) := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
-- all-carriers-in-cases
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 4 4 ((2 : ℚ) / 1) ((5 : ℚ) / 3) ((4 : ℚ) / 1) ((1 : ℚ) / 3) ((1 : ℚ) / 3) ((1 : ℚ) / 2) ((7744 : ℚ) / 243) ((7744 : ℚ) / 243) = .certified (3) := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
-- forged-lower-bound
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 1 2 ((2 : ℚ) / 1) ((3 : ℚ) / 2) ((2 : ℚ) / 1) ((1 : ℚ) / 2) ((1 : ℚ) / 2) ((1 : ℚ) / 2) ((2 : ℚ) / 1) ((1 : ℚ) / 1) = .rejected := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
-- forged-upper-bound
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 1 2 ((2 : ℚ) / 1) ((3 : ℚ) / 2) ((2 : ℚ) / 1) ((1 : ℚ) / 2) ((1 : ℚ) / 2) ((1 : ℚ) / 2) ((1 : ℚ) / 1) ((1 : ℚ) / 2) = .rejected := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
-- reversed-root-bracket
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 1 2 ((2 : ℚ) / 1) ((3 : ℚ) / 2) ((2 : ℚ) / 1) ((3 : ℚ) / 5) ((2 : ℚ) / 5) ((1 : ℚ) / 2) ((1 : ℚ) / 1) ((1 : ℚ) / 1) = .rejected := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
-- invalid-root-sign
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 1 2 ((2 : ℚ) / 1) ((3 : ℚ) / 2) ((2 : ℚ) / 1) ((3 : ℚ) / 5) ((7 : ℚ) / 10) ((1 : ℚ) / 2) ((1 : ℚ) / 1) ((1 : ℚ) / 1) = .rejected := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
-- zero-denominator-endpoint
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 1 2 ((2 : ℚ) / 1) ((3 : ℚ) / 2) ((2 : ℚ) / 1) ((1 : ℚ) / 2) ((1 : ℚ) / 2) ((0 : ℚ) / 1) ((1 : ℚ) / 1) ((1 : ℚ) / 1) = .rejected := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
-- upper-comparator-endpoint
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 1 2 ((2 : ℚ) / 1) ((3 : ℚ) / 2) ((2 : ℚ) / 1) ((1 : ℚ) / 2) ((1 : ℚ) / 2) ((1 : ℚ) / 1) ((1 : ℚ) / 1) ((1 : ℚ) / 1) = .rejected := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
-- invalid-posterior-count
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 3 2 ((2 : ℚ) / 1) ((3 : ℚ) / 2) ((2 : ℚ) / 1) ((1 : ℚ) / 2) ((1 : ℚ) / 2) ((1 : ℚ) / 2) ((1 : ℚ) / 1) ((1 : ℚ) / 1) = .rejected := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
-- nonpositive-lower-bound
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 1 2 ((2 : ℚ) / 1) ((3 : ℚ) / 2) ((2 : ℚ) / 1) ((1 : ℚ) / 2) ((1 : ℚ) / 2) ((1 : ℚ) / 2) ((0 : ℚ) / 1) ((1 : ℚ) / 1) = .rejected := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]
-- zero-carriers-root-domain
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : certifiedScoreDecision 0 0 ((2 : ℚ) / 1) ((1 : ℚ) / 2) ((1 : ℚ) / 1) ((1 : ℚ) / 2) ((1 : ℚ) / 2) ((1 : ℚ) / 2) ((1 : ℚ) / 1) ((1 : ℚ) / 1) = .rejected := by
  norm_num [certifiedScoreDecision, scoreIntervalCheck, scoreIntervalCondition, rootBracketCondition, QR, scoreRational, scoreLowerTailR, scoreUpperTailR, rationalTier, Finset.sum_Icc_succ_top, Nat.choose]

-- Availability cannot become an available neutral rank.
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : ¬ pairedScoreable (none : Option ℤ) (some 0) := by decide
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : pairedScoreable (some 0) (some 0) := by decide
-- Sampling endpoints and off-support events.
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : eventProbability 0 0 {0} = 1 := by norm_num [eventProbability, binomialMass]
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : eventProbability 0 1 {1} = 0 := by norm_num [eventProbability]
-- Boundary assignments are inclusive on both signed sides.
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : rationalTier (52 / 25) = 1 := by norm_num [rationalTier]
set_option maxRecDepth 10000 in
set_option maxHeartbeats 2000000 in
-- Closed rational fixture; the shared finite budget avoids native evaluation.
example : rationalTier (25 / 52) = -1 := by norm_num [rationalTier]
