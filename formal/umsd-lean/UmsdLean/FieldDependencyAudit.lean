import Lean

open Lean Elab Command

/-!
A deliberately bounded dependency audit for UMSD-GEN reference theorems.

The command inspects the elaborated proof value and extracts direct references
to generated CandidateStructure axiom projections (the law_* fields). It
compares that set with the expected axiom-field list and fails on a mismatch.

This is not a general transitive proof-dependency analyser. To avoid silently
under-reporting, it rejects a proof that delegates to another declaration in
the UMSDGenVerification namespace. Global Lean axioms remain a separate audit
reported by #print axioms.
-/

syntax (name := umsdAssertCandidateFields)
  "#umsd_assert_candidate_fields " ident " => " "[" ident,* "]" : command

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
