/-
Exploratory: does Lean spend time or memory on core `.olean.private` parts that a module-system
build does not need? Lake's map has no entries for core (Init/Std/Lean/Lake), so Lean reads every
part it finds. Mode `lake` imports exactly like a build; mode `core-exported` also maps each core
module to its `.olean` alone (the selection Lake makes for a plain, non-`import all` import).
Usage: lake env lean --run CoreProbe.lean SETUP.json SOURCE.lean (lake|core-exported)
-/
import Lean
open Lean

partial def coreOleans (dir : System.FilePath) : IO (Array System.FilePath) := do
  let mut out := #[]
  for e in ← dir.readDir do
    if ← e.path.isDir then out := out ++ (← coreOleans e.path)
    else if e.path.extension == some "olean" then out := out.push e.path
  return out

unsafe def main (args : List String) : IO UInt32 := do
  enableInitializersExecution
  let [setupPath, srcPath, mode] := args | return 2
  let setup ← ModuleSetup.load setupPath
  let src ← IO.FS.readFile srcPath
  let (header, _, _) ← Parser.parseHeader (Parser.mkInputContext src srcPath)
  let imports := Elab.headerToImports header
  let sysroot ← findSysroot
  initSearchPath sysroot
  let mut arts := setup.importArts
  if mode == "core-exported" then
    let lib := sysroot / "lib" / "lean"
    for o in ← coreOleans lib do
      let rel := (o.toString.drop (lib.toString.length + 1)).dropEnd 6
      let mod := ((rel.toString).splitOn "/").foldl Name.str .anonymous
      if arts.contains mod then continue
      let ir ← #[o.withExtension "ir.sig", o.withExtension "ir"].filterM (·.pathExists)
      arts := arts.insert mod (.ofArrays #[#[o], ir])
  let t0 ← IO.monoMsNow
  let env ← importModules imports {} (loadExts := true) (level := .exported) (arts := arts)
  let t1 ← IO.monoMsNow
  IO.println s!"{mode} modules={env.header.modules.size} consts={env.constants.map₁.size} importMs={t1 - t0}"
  return 0
