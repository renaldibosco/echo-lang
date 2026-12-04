> **This branch is Echo 1 (v0.3), the older language.** The current language is **Echo 2** on the `main` branch.
> Echo 1 v0.3 added `blueprint` (classes), `unless`, `repeat until`, `increase`/`decrease`, a bytecode VM
> (`echo/vm.py`, `python ec.py --bytecode file.echo`), nearest-neighbor Tm, and a primer checker
> (`my-language/programs/primer_checker.echo`). Windows exe: run `my-language/build_echo.bat`.

# Echo

A small programming language with English-like words, made for **biology**. Built by Reno, local on your laptop.

Echo knows DNA, RNA, proteins and genomes: translate genes, find restriction sites, align sequences, read GenBank files and hunt for ART-like repeat arrays.

```
let gene be dna("ATG GCC ATT GTA ATG GGC TGA")
show translate(gene)            # MAIVMG*
show gc_content(gene), "% GC"
for each name in ["EcoRI", "BamHI"]
  show name, cut_sites(gene, name)
end
```

## Run it

Needs Python 3.10+ (already on your laptop).

    python ec.py examples\01_hello.echo      run a program
    python ec.py                             interactive REPL
    python ec.py -e "show 2 ^ 10"            one line
    python ec.py --tokens file.echo          see stage 1: tokens
    python ec.py --ast file.echo             see stage 2: the syntax tree
    python ec.py --check file.echo           find mistakes without running
    python tests\run_tests.py                run the test suite

Optional: add this folder to your PATH, then you can type  ec file.echo  anywhere.

## Folders

    echo\          the language itself (read it in this order)
      lexer.py        stage 1  text -> tokens
      parser.py       stage 2  tokens -> syntax tree
      interpreter.py  stage 3  walks the tree and runs it
      stdlib.py       the built-in functions (text, lists, files, JSON, cyber tools)
      biolib.py       Echo Bio: DNA, RNA, proteins, genomes, ART hunting
      errors.py       friendly error messages
      cli.py          command line + REPL
    examples\      programs, easiest first (20-24 are biology; data\ has a practice genome)
    tests\         22 automated tests
    docs\          GUIDE.md (every word in the language), HOW_IT_WORKS.md, ROADMAP.md
    vscode-echo\   colours + snippets for .echo files in VS Code

## VS Code colours

Copy the folder  vscode-echo  into  %USERPROFILE%\.vscode\extensions\echo-lang
then restart VS Code. Files ending in .echo get colours, auto-indent and snippets.
