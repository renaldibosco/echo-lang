# Where Echo goes next

## Version 0.1 (now)
Tree-walking interpreter in Python, 64 built-ins, modules, errors with hints, REPL, VS Code colours.

## Version 0.2 (biology)
Echo Bio: 35 biology built-ins (central dogma, ORFs, alignment, restriction enzymes, GenBank/FASTA, NCBI download, ART repeat-array hunting).

## Biology next
- Scan many genomes in one program (a folder of .gb files) and write a results table.
- Protein family search (call HMMER from Echo) to find RT genes that are not annotated.
- FASTQ reading and quality scores (sequencing data).
- Simple charts: GC content along a genome, repeat maps.

## Next steps, in order of learning value
1. **More words:** `unless`, `increase x by 1`, `repeat until`, `blueprint` (classes), `check ... otherwise` shortcuts.
2. **Language server:** red underlines and hover help in VS Code (parser errors already carry line numbers).
3. **Bytecode + virtual machine:** compile the tree into simple instructions and run them in a loop. This is how Python and Java work, and it is much faster.
4. **Static checks:** warn about unused variables and wrong types before running.
5. **Rewrite the interpreter in C or Rust:** native speed, and you learn memory and pointers (core cyber skills).
6. **Compile to a real program:** output C, assembly, or machine code so Echo does not need Python.
7. **Write the Echo interpreter in Echo itself** (self-hosting), like real languages did.

## Security notes
- Echo has file and network functions, so only run `.echo` programs you trust, like any script.
- `port_open` is limited to your own machine on purpose.
- A custom language is not security by itself. Real security comes from design, encryption and testing.
