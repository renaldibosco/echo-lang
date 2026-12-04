# Echo language guide

Echo is a biology-first language: alongside the normal words below it has built-in tools for DNA, RNA, proteins and whole genomes (see **Biology** near the end).

Every program is plain text in a file ending in `.echo`. One statement per line. Blocks end with `end`.

## Comments
    note This whole line is a comment (the word note must start the line)
    show 5   # this is a comment at the end of a line

## Values
| Kind | Examples |
|---|---|
| number | `42`  `3.14`  `-7` |
| text | `"hello"`  `"Hi {name}"` (anything in `{ }` is calculated)  `"\n"` new line, `\{` a literal brace |
| yes/no | `yes`  `no` |
| nothing | `nothing` |
| list | `[1, 2, 3]`  `["a", 5, yes]` |
| map | `{name: "Reno", age: 19}`  `{"key": 1, 2: "two"}` |
| function | made with `define` |

Empty text, empty list/map, `0`, `no` and `nothing` count as "false" in conditions. Everything else is "true".

## Variables
    let age be 19          create
    set age to age + 1     change (must already exist)
    ask "Name? " into name read from the keyboard (always text; use number(...) to convert)

## Showing things
    show "total:", 2 + 3   # several values, joined with spaces

## Maths
`+  -  *  /  %  ^` and brackets. `^` is power. `10 / 5` is `2`, `10 / 4` is `2.5`.
`"ab" * 3` is `"ababab"`.  Text + anything joins: `"Age " + 19`.

## Comparing and logic
| Say | Means |
|---|---|
| `a is b` or `a == b` | equal |
| `a is not b` or `a != b` | different |
| `a is more than b` / `a > b` | greater |
| `a is less than b` / `a < b` | smaller |
| `a is at least b` / `>=` | greater or equal |
| `a is at most b` / `<=` | smaller or equal |
| `list contains x`, `text contains t`, `map contains key` | membership |
| `x in list` | same, reversed |
| `and` `or` `not` | logic |

## Decisions
    when score is at least 90
      show "A"
    otherwise when score is at least 60
      show "B"
    otherwise
      show "Keep going"
    end

## Loops
    repeat 3 times ... end
    while n is less than 10 ... end
    for each item in list ... end
    for each i, item in list ... end         # i is the position (starts at 0)
    for each key, value in map ... end
    for each i from 1 to 10 ... end          # includes 10
    for each i from 10 to 0 step -5 ... end
    stop      leave the loop
    skip      jump to the next round

## Lists and maps
    let l be [10, 20, 30]
    l[0]  l[-1]  length(l)           # positions start at 0, -1 is the last
    add 40 to l        remove 20 from l       set l[0] to 99
    let m be {name: "Reno"}
    m.name   m["name"]   set m.age to 19   remove "age" from m
    keys(m)  values(m)  has(m, "name")

## Functions
    define greet(name, greeting: "Hello")      # greeting is optional
      give greeting + ", " + name
    end
    show greet("Reno")
    show greet("Reno", "Welcome")

Functions are values: pass them to `map`, `filter`, `reduce`, `sort`. They remember the variables around them (closures).

## Errors
    try
      show 10 / 0
    on error as e
      show "oops:", e
    end
    fail "something went wrong"          # make your own error

## Modules
    use "tools.echo"                     # then:  tools.square(5)
    use "tools.echo" as t                # then:  t.square(5)

## Built-in functions
**Basics:** text number type length expect exit
**Maths:** round floor ceil sqrt abs min max sum random
**Text:** upper lower title trim split join replace starts_with ends_with find lines matches (regex)
**Lists:** numbers sort reverse unique first last slice map filter reduce copy
**Maps:** keys values has
**Time:** now today clock sleep
**Files and data:** read_file write_file append_file file_exists list_files delete_file to_json from_json
**Cyber (defensive/learning):** sha256 sha1 md5 hmac_sha256 file_hash base64_encode base64_decode token password_strength port_open

`port_open(host, port)` only works on your own machine (`127.0.0.1` / `localhost`). That is deliberate: only test systems you own or have written permission to test.

`numbers(5)` is `[1,2,3,4,5]`, `numbers(2, 6)` is `[2..6]`, `numbers(0, 10, 5)` is `[0, 5, 10]`.
`slice(x, a, b)` takes positions a up to (not including) b.

## Biology (Echo Bio)
Positions count the biology way: the first base is **1**, and ranges include both ends.
Sequences are plain text, so every text tool (`length`, `slice`, `contains`, `for each`) also works on them.

**Making sequences**
| Word | What it does |
|---|---|
| `dna(t)` `rna(t)` `protein(t)` | clean text into a sequence (capitals, no spaces/numbers) and check the letters |
| `is_dna(t)` | yes/no |
| `random_dna(n, seed)` `shuffle_dna(s, seed)` | practice data, and "is it chance?" tests |

**Central dogma**
| Word | What it does |
|---|---|
| `complement(s)` `reverse_complement(s)` (short: `revcomp`) | the other strand |
| `transcribe(dna)` | DNA -> RNA |
| `reverse_transcribe(rna)` | RNA -> DNA, what a reverse transcriptase does |
| `translate(s, frame, to_stop)` | DNA/RNA -> protein (bacterial code, `*` = stop). frame 1-3 |
| `codons(s)` | split into 3-letter codons |

**Measuring and comparing**
| Word | What it does |
|---|---|
| `gc_content(s)` | % of G + C |
| `base_counts(s)` | `{"A": 5, "C": 5, ...}` |
| `melting_temp(primer)` | primer Tm in degrees C (approximate) |
| `protein_weight(p)` | mass in Daltons |
| `hamming(a, b)` | number of differences (same length) |
| `align(a, b)` | global alignment: `.top .middle .bottom .identity .score` |

**Searching**
| Word | What it does |
|---|---|
| `find_motif(s, motif, mismatches)` | positions of a motif (`N` matches anything) |
| `find_pattern(text, regex)` | protein motifs with positions, e.g. `find_pattern(p, "[YF].DD")` |
| `cut_sites(s, "EcoRI")` `enzymes()` | restriction enzyme sites (16 common enzymes) |
| `is_palindrome(site)` | reads the same on both strands? |
| `region(s, from, to)` | bases from..to (1-based, both ends included) |
| `orfs(s, min_aa)` | open reading frames on both strands: `.start .end .strand .length .protein` |

**Genomes**
| Word | What it does |
|---|---|
| `fetch_genbank(accession, email)` | download from NCBI, saved as `<accession>.gb`; returns the file name |
| `read_genbank(file)` | `.id .description .length .sequence .genes` |
| each gene | `.start .end .strand .product .locus_tag .protein .length` |
| `upstream(seq, gene, n)` `downstream(seq, gene, n)` | DNA before/after a gene, in the gene's direction |
| `next_gene(genes, gene)` | next gene downstream on the same strand (a possible partner) |
| `read_fasta(file)` `write_fasta(file, records)` | records are `{name: ..., sequence: ...}` |

**ART hunting**
| Word | What it does |
|---|---|
| `find_array(s, word, min_gap, max_gap, mismatches)` | best evenly spaced repeat array: `.copies .positions .consensus .distances .words` (defaults 14, 100, 450, 2) |
| `array_test(s, shuffles)` | compares with shuffled DNA: `.copies .best_random .real` |

Try `examples/20_bio_dna_basics.echo` to `24_bio_art_hunter.echo`.

## Reserved words (cannot be variable names)
show let set ask when otherwise end repeat while for define give stop skip try fail use and or not is yes no nothing
(`add` and `remove` can still be function names.)
