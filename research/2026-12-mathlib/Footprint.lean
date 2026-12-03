/-
Prints the compiled artifacts that a Lean build loads to import one module.

Usage (inside the measured project): lake env lean --run Footprint.lean SETUP.json SOURCE.lean
SETUP.json is the output of `lake query --json +Mod:setup`.

Selection rule, copied from Lean `importModulesCore` / `readModuleDataPartsOfMod`:
- a module with an entry in `importArts` loads `ImportArtifacts.oleanParts (inServer := false)`;
- a module without an entry (core: Init, Std, Lean) is found on the search path, and Lean reads
  every data part that exists ("opportunistically load all available parts").
IR bytes are reported as available bytes only; the exact IR load set is internal to Lean.
-/
import Lean
open Lean

def fileBytes (p : System.FilePath) : IO Nat := do
  return (← p.metadata).byteSize.toNat

def partsJson (ps : Array System.FilePath) : IO (Array Json × Nat) := do
  let mut out := #[]
  let mut total := 0
  for p in ps do
    let b ← fileBytes p
    total := total + b
    out := out.push (Json.mkObj [("path", toJson p.toString), ("bytes", toJson b)])
  return (out, total)

def main (args : List String) : IO UInt32 := do
  let [setupPath, srcPath] := args | do IO.eprintln "usage: SETUP.json SOURCE.lean"; return 2
  let setup ← ModuleSetup.load setupPath
  let src ← IO.FS.readFile srcPath
  let (header, _, _) ← Parser.parseHeader (Parser.mkInputContext src srcPath)
  let imports := setup.imports?.getD (Elab.headerToImports header)
  let isModule := Elab.HeaderSyntax.isModule header
  initSearchPath (← findSysroot)
  let t0 ← IO.monoMsNow
  let env ← importModules imports {} (loadExts := false)
    (level := if isModule then .exported else .private) (arts := setup.importArts)
  let t1 ← IO.monoMsNow
  let mut mods := #[]
  for m in env.header.modules do
    let (dataParts, irParts, source) ← match setup.importArts.find? m.module with
      | some arts => pure (arts.oleanParts false, arts.irParts, "lake")
      | none => do
        let o ← findOLean m.module
        let s := OLeanLevel.server.adjustFileName o
        let p := OLeanLevel.private.adjustFileName o
        let mut d := #[o]
        if ← s.pathExists then d := d.push s
        if ← p.pathExists then d := d.push p
        let mut ir := #[]
        for ext in ["ir.sig", "ir"] do
          if ← (o.withExtension ext).pathExists then ir := ir.push (o.withExtension ext)
        pure (d, ir, "searchPath")
    let dataParts := if m.hasData then dataParts else #[]
    let (dj, db) ← partsJson dataParts
    let (ij, ib) ← partsJson irParts
    mods := mods.push <| Json.mkObj [
      ("module", toJson m.module.toString), ("source", toJson source),
      ("hasData", toJson m.hasData), ("importAll", toJson m.importAll),
      ("irPhases", toJson (reprStr m.irPhases)),
      ("data", Json.arr dj), ("dataBytes", toJson db),
      ("irAvailable", Json.arr ij), ("irAvailableBytes", toJson ib)]
  IO.println <| Json.compress <| Json.mkObj [
    ("schema", toJson (1 : Nat)), ("root", toJson setup.name.toString),
    ("isModule", toJson isModule), ("leanVersion", toJson Lean.versionString),
    ("importMs", toJson (t1 - t0)), ("modules", Json.arr mods)]
  return 0
