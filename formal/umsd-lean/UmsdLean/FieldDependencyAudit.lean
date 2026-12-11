import Lean

open Lean Elab Command

/-!
UMSD-GEN candidate axiom-field dependency audits.

The direct command checks only references in the root proof expression.
The transitive command additionally expands accessible declarations below the
UMSDGenVerification namespace. It fails closed if one of those local
declarations has no inspectable value. Imported/global declarations are not
recursively expanded; global Lean axioms remain a separate audit reported by
#print axioms.

This is a bounded proof-expression dependency audit, not a proof of logical
independence, minimality, or semantic necessity of an axiom field.
-/

/-- Check that a proof directly references exactly the declared candidate axiom fields. -/
syntax (name := umsdAssertCandidateFields)
  "#umsd_assert_candidate_fields " ident " => " "[" ident,* "]" : command

/-- Expand local helper declarations while collecting generated candidate law projections. -/
partial def collectTransitiveCandidateFields
    (env : Environment) (proofValue : Expr) (visited : List Name := []) :
    CommandElabM (List String × List Name) := do
  let mut fields : List String := []
  let mut expanded : List Name := []
  for usedName in proofValue.getUsedConstants do
    let components := usedName.toString.splitOn "."
    if components.contains "CandidateStructure" then
      match components.getLast? with
      | some fieldName =>
          if fieldName.startsWith "law_" then
            fields := fields ++ [fieldName]
      | none => pure ()
    else if components.contains "UMSDGenVerification" then
      if visited.contains usedName then
        pure ()
      else
        let some info := env.find? usedName
          | throwError m!"transitive dependency audit cannot find local declaration: {usedName}"
        let some helperValue := info.value? (allowOpaque := true)
          | throwError m!"transitive dependency audit refuses local declaration without an inspectable value: {usedName}"
        let (nestedFields, nestedExpanded) ←
          collectTransitiveCandidateFields env helperValue (usedName :: visited)
        fields := fields ++ nestedFields
        expanded := expanded ++ [usedName] ++ nestedExpanded
  return (fields.eraseDups, expanded.eraseDups)

elab_rules : command
  | `(#umsd_assert_candidate_fields $decl:ident => [$[$expected:ident],*]) => do
      let env ← getEnv
      let declName := decl.getId
      let some info := env.find? declName
        | throwError m!"unknown proof declaration: {declName}"
      let some proofValue := info.value? (allowOpaque := true)
        | throwError m!"declaration has no accessible proof/value: {declName}"

      let usedConstants := proofValue.getUsedConstants

      let delegatesToLocalHelper := usedConstants.any fun usedName =>
        let components := usedName.toString.splitOn "."
        components.contains "UMSDGenVerification" && usedName != declName
      if delegatesToLocalHelper then
        throwError m!"dependency audit refuses helper-theorem references in {declName}; inline or audit the helper separately"

      let actualFields := usedConstants.filterMap fun usedName =>
        let components := usedName.toString.splitOn "."
        if components.contains "CandidateStructure" then
          match components.getLast? with
          | some fieldName =>
              if fieldName.startsWith "law_" then some fieldName else none
          | none => none
        else
          none

      let actual := actualFields.toList.eraseDups
      let expectedNames := expected.toList.map fun field => field.getId.toString
      let expectedUnique := expectedNames.eraseDups
      let dependencySetsAgree :=
        actual.length == expectedUnique.length &&
        actual.all (fun fieldName => expectedUnique.contains fieldName)

      if !dependencySetsAgree then
        throwError m!"candidate field dependency mismatch for {declName}\nexpected: {expectedUnique}\nactual: {actual}"

      logInfo m!"UMSD_FIELD_DEPENDENCY_AUDIT passed: {declName} => {actual}"


/-- Check candidate axiom-field dependencies after expanding local verifier helpers. -/
syntax (name := umsdAssertCandidateFieldsTransitive)
  "#umsd_assert_candidate_fields_transitive " ident " => " "[" ident,* "]" : command

elab_rules : command
  | `(#umsd_assert_candidate_fields_transitive $decl:ident => [$[$expected:ident],*]) => do
      let env ← getEnv
      let declName := decl.getId
      let some info := env.find? declName
        | throwError m!"unknown proof declaration: {declName}"
      let some proofValue := info.value? (allowOpaque := true)
        | throwError m!"declaration has no accessible proof/value: {declName}"

      let (actual, expandedHelpers) ← collectTransitiveCandidateFields env proofValue [declName]
      let expectedNames := expected.toList.map fun field => field.getId.toString
      let expectedUnique := expectedNames.eraseDups
      let dependencySetsAgree :=
        actual.length == expectedUnique.length &&
        actual.all (fun fieldName => expectedUnique.contains fieldName)

      if !dependencySetsAgree then
        throwError m!"transitive candidate field dependency mismatch for {declName}\nexpected: {expectedUnique}\nactual: {actual}\nexpanded local declarations: {expandedHelpers}"

      logInfo m!"UMSD_TRANSITIVE_FIELD_DEPENDENCY_AUDIT passed: {declName} => {actual}; expanded: {expandedHelpers}"
