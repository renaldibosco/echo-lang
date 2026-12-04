"""Echo Bio: biology built-ins (DNA, RNA, proteins, genes, genomes, ART hunting).

Positions are counted the biology way: the first base is position 1, and
ranges include both ends (region(seq, 1, 3) is the first three bases).
"""
import math
import os
import random
import re
import urllib.parse
import urllib.request
from collections import Counter

from .errors import EchoError
from .interpreter import Builtin, fmt, is_num, type_name

# Bacterial / phage genetic code (NCBI table 11; same amino acids as the standard code)
_BASES = "TCAG"
_AA = "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
CODON_TABLE = {a + b + c: _AA[16 * i + 4 * j + k]
               for i, a in enumerate(_BASES) for j, b in enumerate(_BASES) for k, c in enumerate(_BASES)}
STOPS = {"TAA", "TAG", "TGA"}
COMPLEMENT = str.maketrans("ACGTUNRYKMSWBDHVacgtunrykmswbdhv", "TGCAANYRMKSWVHDBtgcaanyrmkswvhdb")

# Average residue masses (Daltons) for protein weight
AA_MASS = {"A": 71.0788, "R": 156.1875, "N": 114.1038, "D": 115.0886, "C": 103.1388, "E": 129.1155,
           "Q": 128.1307, "G": 57.0519, "H": 137.1411, "I": 113.1594, "L": 113.1594, "K": 128.1741,
           "M": 131.1926, "F": 147.1766, "P": 97.1167, "S": 87.0782, "T": 101.1051, "W": 186.2132,
           "Y": 163.1760, "V": 99.1326}

# Restriction enzymes: name -> recognition site (5' to 3')
ENZYMES = {"EcoRI": "GAATTC", "BamHI": "GGATCC", "HindIII": "AAGCTT", "NotI": "GCGGCCGC",
           "XhoI": "CTCGAG", "PstI": "CTGCAG", "SmaI": "CCCGGG", "EcoRV": "GATATC",
           "KpnI": "GGTACC", "SacI": "GAGCTC", "XbaI": "TCTAGA", "NcoI": "CCATGG",
           "NdeI": "CATATG", "SalI": "GTCGAC", "SpeI": "ACTAGT", "BglII": "AGATCT"}


def install(interp):
    env = interp.builtins

    def reg(name, min_args=0, max_args=None):
        def deco(fn):
            env.vars[name] = Builtin(name, fn, min_args, max_args if max_args is not None else min_args)
            return fn
        return deco

    def text_arg(v, fname):
        if not isinstance(v, str):
            raise EchoError(f"{fname} needs text (a sequence), but got a {type_name(v)}.")
        return v

    def int_arg(v, fname, what="a whole number"):
        if not is_num(v) or v != int(v):
            raise EchoError(f"{fname} needs {what}, but got {fmt(v, True)}.")
        return int(v)

    def clean(v, fname, allowed, kind):
        s = re.sub(r"[\s\d]", "", text_arg(v, fname)).upper()
        bad = sorted(set(s) - set(allowed))
        if bad:
            letters = ", ".join(bad[:8])
            raise EchoError(f"{fname}: {letters} cannot be in {kind}.",
                            hint=f"{kind[0].upper() + kind[1:]} may only contain the letters: {' '.join(allowed)}")
        return s

    def seq_arg(v, fname):
        """DNA or RNA, cleaned. Accepts IUPAC ambiguity letters."""
        return clean(v, fname, "ACGTUNRYKMSWBDHV", "a DNA or RNA sequence")

    def gene_arg(g, fname):
        if not isinstance(g, dict) or not all(k in g for k in ("start", "end", "strand")):
            raise EchoError(f"{fname} needs a gene map with start, end and strand (from read_genbank or orfs).")
        return int(g["start"]), int(g["end"]), g["strand"]

    def revcomp(s):
        return s.translate(COMPLEMENT)[::-1]

    def translate_seq(s, to_stop=False):
        s = s.replace("U", "T")
        out = []
        for i in range(0, len(s) - 2, 3):
            aa = CODON_TABLE.get(s[i:i + 3], "X")
            if aa == "*" and to_stop:
                break
            out.append(aa)
        return "".join(out)

    # ---------------- making and checking sequences ----------------
    @reg("dna", 1)
    def _dna(t):
        """Clean text into DNA: capitals, no spaces or numbers, only A C G T N."""
        return clean(t, "dna", "ACGTN", "DNA")

    @reg("rna", 1)
    def _rna(t):
        return clean(t, "rna", "ACGUN", "RNA")

    @reg("protein", 1)
    def _protein(t):
        return clean(t, "protein", "ACDEFGHIKLMNPQRSTVWYX*", "a protein")

    @reg("is_dna", 1)
    def _is_dna(t):
        return isinstance(t, str) and re.fullmatch(r"[ACGTNacgtn\s]+", t) is not None

    @reg("random_dna", 1, 2)
    def _random_dna(n, seed=None):
        n = int_arg(n, "random_dna", "a length")
        if not 0 <= n <= 10_000_000:
            raise EchoError("random_dna: length must be between 0 and 10,000,000.")
        rng = random.Random(seed)
        return "".join(rng.choice("ACGT") for _ in range(n))

    @reg("shuffle_dna", 1, 2)
    def _shuffle_dna(s, seed=None):
        letters = list(seq_arg(s, "shuffle_dna"))
        random.Random(seed).shuffle(letters)
        return "".join(letters)

    # ---------------- central dogma ----------------
    @reg("complement", 1)
    def _complement(s):
        s = seq_arg(s, "complement")
        c = s.translate(COMPLEMENT)
        return c.replace("T", "U") if "U" in s else c

    @reg("reverse_complement", 1)
    def _reverse_complement(s):
        s = seq_arg(s, "reverse_complement")
        c = revcomp(s)
        return c.replace("T", "U") if "U" in s else c

    env.vars["revcomp"] = env.vars["reverse_complement"]

    @reg("transcribe", 1)
    def _transcribe(s):
        """DNA -> RNA (T becomes U)."""
        return seq_arg(s, "transcribe").replace("T", "U")

    @reg("reverse_transcribe", 1)
    def _reverse_transcribe(s):
        """RNA -> DNA, what a reverse transcriptase does (U becomes T)."""
        return seq_arg(s, "reverse_transcribe").replace("U", "T")

    @reg("translate", 1, 3)
    def _translate(s, frame=1, to_stop=False):
        """DNA or RNA -> protein. frame is 1, 2 or 3. Stops are shown as *."""
        s = seq_arg(s, "translate")
        frame = int_arg(frame, "translate", "a frame of 1, 2 or 3")
        if frame not in (1, 2, 3):
            raise EchoError("translate: the frame must be 1, 2 or 3.")
        return translate_seq(s[frame - 1:], bool(to_stop))

    @reg("codons", 1)
    def _codons(s):
        s = seq_arg(s, "codons")
        return [s[i:i + 3] for i in range(0, len(s) - 2, 3)]

    # ---------------- measuring ----------------
    @reg("gc_content", 1)
    def _gc(s):
        s = seq_arg(s, "gc_content")
        acgt = sum(s.count(b) for b in "ACGTU")
        if acgt == 0:
            return 0
        return round(100 * (s.count("G") + s.count("C")) / acgt, 2)

    @reg("base_counts", 1)
    def _base_counts(s):
        c = Counter(seq_arg(s, "base_counts"))
        return {b: c.get(b, 0) for b in sorted(c, key=lambda x: "ACGTUN".find(x) if x in "ACGTUN" else 9)}

    # Nearest-neighbor table, SantaLucia (1998) unified values: dH kcal/mol, dS cal/(K mol)
    NN = {"AA": (-7.9, -22.2), "AT": (-7.2, -20.4), "TA": (-7.2, -21.3), "CA": (-8.5, -22.7),
          "GT": (-8.4, -22.4), "CT": (-7.8, -21.0), "GA": (-8.2, -22.2), "CG": (-10.6, -27.2),
          "GC": (-9.8, -24.4), "GG": (-8.0, -19.9)}
    PAIR = str.maketrans("ACGT", "TGCA")

    def nn_step(pair):
        if pair in NN:
            return NN[pair]
        return NN[pair.translate(PAIR)[::-1]]           # TT is the same stack as AA, and so on

    @reg("melting_temp", 1, 3)
    def _tm(primer, salt_mM=50, primer_nM=250):
        """Melting temperature (degrees C) by the nearest-neighbor method (SantaLucia 1998),
        with a salt correction. Defaults: 50 mM Na+, 250 nM primer (typical PCR)."""
        s = clean(primer, "melting_temp", "ACGT", "a primer")
        if len(s) < 2:
            raise EchoError("melting_temp: a primer needs at least 2 bases.")
        for v, what in ((salt_mM, "salt (mM)"), (primer_nM, "primer amount (nM)")):
            if not isinstance(v, (int, float)) or isinstance(v, bool) or v <= 0:
                raise EchoError(f"melting_temp: {what} must be a number above 0.")
        dh, ds = 0.0, 0.0
        for i in range(len(s) - 1):
            h, e = nn_step(s[i:i + 2])
            dh += h; ds += e
        for end in (s[0], s[-1]):                       # initiation, depends on the end bases
            if end in "GC":
                dh += 0.1; ds += -2.8
            else:
                dh += 2.3; ds += 4.1
        self_comp = s == s.translate(PAIR)[::-1]
        if self_comp:
            ds += -1.4
        ds += 0.368 * (len(s) - 1) * math.log(salt_mM / 1000)       # salt correction
        ct = primer_nM * 1e-9
        tm = dh * 1000 / (ds + 1.987 * math.log(ct if self_comp else ct / 4)) - 273.15
        return round(tm, 1)

    @reg("melting_temp_basic", 1)
    def _tm_basic(primer):
        """The simple school formula (Wallace rule / GC formula). Less accurate."""
        s = clean(primer, "melting_temp_basic", "ACGT", "a primer")
        n = len(s)
        if n == 0:
            raise EchoError("melting_temp_basic: the primer is empty.")
        gc = s.count("G") + s.count("C")
        if n < 14:
            return 2 * (n - gc) + 4 * gc                       # Wallace rule
        return round(64.9 + 41 * (gc - 16.4) / n, 1)          # basic formula for longer primers

    @reg("protein_weight", 1)
    def _protein_weight(p):
        """Approximate mass of a protein in Daltons (divide by 1000 for kDa)."""
        p = clean(p, "protein_weight", "ACDEFGHIKLMNPQRSTVWYX*", "a protein").replace("*", "")
        return round(sum(AA_MASS.get(a, 110.0) for a in p) + 18.015, 1) if p else 0

    @reg("hamming", 2)
    def _hamming(a, b):
        a, b = text_arg(a, "hamming").upper(), text_arg(b, "hamming").upper()
        if len(a) != len(b):
            raise EchoError(f"hamming needs two sequences of the same length ({len(a)} vs {len(b)}).",
                            hint="For different lengths use align(a, b).")
        return sum(x != y for x, y in zip(a, b))

    # ---------------- searching ----------------
    def motif_hits(s, motif, mm):
        k, out, i = len(motif), [], 0
        if k == 0:
            raise EchoError("The motif is empty.")
        while i <= len(s) - k:
            diffs = 0
            for x, y in zip(s[i:i + k], motif):
                if y != "N" and x != y:
                    diffs += 1
                    if diffs > mm:
                        break
            if diffs <= mm:
                out.append(i)
            i += 1
        return out

    @reg("find_motif", 2, 3)
    def _find_motif(s, motif, mismatches=0):
        """Every position (1-based) where motif appears. N in the motif matches any base."""
        s, motif = seq_arg(s, "find_motif"), seq_arg(motif, "find_motif")
        return [i + 1 for i in motif_hits(s, motif, int_arg(mismatches, "find_motif"))]

    @reg("find_pattern", 2)
    def _find_pattern(t, pattern):
        """Regex search with positions, for protein motifs like "[YF].DD"."""
        t = text_arg(t, "find_pattern")
        try:
            return [{"position": m.start() + 1, "match": m.group()} for m in re.finditer(fmt(pattern), t)]
        except re.error as e:
            raise EchoError(f"That pattern is not valid: {e}")

    @reg("enzymes", 0)
    def _enzymes():
        return dict(ENZYMES)

    @reg("cut_sites", 2)
    def _cut_sites(s, enzyme):
        s = seq_arg(s, "cut_sites")
        site = None
        for name, seq in ENZYMES.items():
            if name.lower() == fmt(enzyme).lower():
                site = seq
        if site is None:
            raise EchoError(f'I do not know the enzyme "{fmt(enzyme)}".',
                            hint="Known: " + ", ".join(ENZYMES))
        return [i + 1 for i in motif_hits(s, site, 0)]

    @reg("is_palindrome", 1)
    def _is_palindrome(s):
        """True when a DNA site reads the same on both strands (like GAATTC)."""
        s = seq_arg(s, "is_palindrome")
        return len(s) > 0 and s == revcomp(s)

    @reg("region", 3)
    def _region(s, start, end):
        """Bases from start to end, counting from 1 and including both ends."""
        s = text_arg(s, "region")
        a, b = int_arg(start, "region"), int_arg(end, "region")
        if a < 1 or b < a or b > len(s):
            raise EchoError(f"region: {a} to {b} is outside the sequence (1 to {len(s)}).")
        return s[a - 1:b]

    @reg("orfs", 1, 2)
    def _orfs(s, min_length=100):
        """Open reading frames (ATG ... stop) on both strands, at least min_length amino acids."""
        s = clean(s, "orfs", "ACGTN", "DNA")
        min_aa = int_arg(min_length, "orfs", "a minimum length")
        found, n = [], len(s)
        for strand, seq in (("+", s), ("-", revcomp(s))):
            for frame in range(3):
                i = frame
                while i <= n - 3:
                    if seq[i:i + 3] == "ATG":
                        j = i
                        while j <= n - 3 and seq[j:j + 3] not in STOPS:
                            j += 3
                        if j <= n - 3:                                # has a stop codon
                            prot = translate_seq(seq[i:j])
                            if len(prot) >= min_aa:
                                a, b = i + 1, j + 3                   # 1-based, includes the stop
                                if strand == "-":
                                    a, b = n - b + 1, n - i
                                found.append({"start": a, "end": b, "strand": strand,
                                              "length": len(prot), "protein": prot})
                        i = j + 3
                    else:
                        i += 3
        return sorted(found, key=lambda o: o["start"])

    # ---------------- alignment ----------------
    @reg("align", 2)
    def _align(a, b):
        """Global alignment (Needleman-Wunsch): match +1, mismatch -1, gap -2."""
        a, b = text_arg(a, "align").upper(), text_arg(b, "align").upper()
        if len(a) * len(b) > 2_000_000:
            raise EchoError("align: these sequences are too long for a quick alignment.",
                            hint="Use region(...) to align a smaller piece.")
        M, X, G = 1, -1, -2
        rows, cols = len(a) + 1, len(b) + 1
        score = [[0] * cols for _ in range(rows)]
        for i in range(1, rows): score[i][0] = i * G
        for j in range(1, cols): score[0][j] = j * G
        for i in range(1, rows):
            ai, prev, cur = a[i - 1], score[i - 1], score[i]
            for j in range(1, cols):
                cur[j] = max(prev[j - 1] + (M if ai == b[j - 1] else X), prev[j] + G, cur[j - 1] + G)
        top, bot, i, j = [], [], len(a), len(b)
        while i > 0 or j > 0:
            if i > 0 and j > 0 and score[i][j] == score[i - 1][j - 1] + (M if a[i - 1] == b[j - 1] else X):
                top.append(a[i - 1]); bot.append(b[j - 1]); i -= 1; j -= 1
            elif i > 0 and score[i][j] == score[i - 1][j] + G:
                top.append(a[i - 1]); bot.append("-"); i -= 1
            else:
                top.append("-"); bot.append(b[j - 1]); j -= 1
        top, bot = "".join(reversed(top)), "".join(reversed(bot))
        mid = "".join("|" if x == y else " " for x, y in zip(top, bot))
        same = mid.count("|")
        return {"score": score[-1][-1], "identity": round(100 * same / len(top), 1) if top else 0,
                "top": top, "middle": mid, "bottom": bot}

    # ---------------- ART hunting: tandem repeat arrays ----------------
    def low_complexity(w):
        return len(set(w)) < 3 or re.search(r"A{6,}|C{6,}|G{6,}|T{6,}", w) is not None

    def copies_of(s, seed, mm):
        out, i, k = [], 0, len(seed)
        while i <= len(s) - k:
            diffs = 0
            for x, y in zip(s[i:i + k], seed):
                if x != y:
                    diffs += 1
                    if diffs > mm:
                        break
            if diffs <= mm:
                out.append(i); i += k
            else:
                i += 1
        return out

    def regular_chain(pos, lo, hi):
        if not pos:
            return []
        best, prev = [1] * len(pos), [-1] * len(pos)
        for j in range(len(pos)):
            for i in range(j):
                if lo <= pos[j] - pos[i] <= hi and best[i] + 1 > best[j]:
                    best[j], prev[j] = best[i] + 1, i
        j, chain = max(range(len(pos)), key=lambda x: best[x]), []
        while j != -1:
            chain.append(pos[j]); j = prev[j]
        return chain[::-1]

    def best_array(s, k, lo, hi, mm, top=20):
        counts = Counter(s[i:i + k] for i in range(len(s) - k + 1))
        seeds = [w for w, _ in counts.most_common() if "N" not in w and not low_complexity(w)][:top]
        best = []
        for w in seeds:
            ch = regular_chain(copies_of(s, w, mm), lo, hi)
            if len(ch) > len(best):
                best = ch
        return best

    def array_args(s, fname, k, lo, hi, mm):
        s = seq_arg(s, fname)
        k, lo, hi, mm = (int_arg(v, fname) for v in (k, lo, hi, mm))
        if not 6 <= k <= 50 or lo < k or hi < lo:
            raise EchoError(f"{fname}: check the settings (word 6-50, min gap at least the word length, max gap >= min gap).")
        return s, k, lo, hi, mm

    @reg("find_array", 1, 5)
    def _find_array(s, word_length=14, min_gap=100, max_gap=450, mismatches=2):
        """Find the best evenly spaced tandem repeat array, like the one that defines ART."""
        s, k, lo, hi, mm = array_args(s, "find_array", word_length, min_gap, max_gap, mismatches)
        chain = best_array(s, k, lo, hi, mm)
        if len(chain) < 3:
            return {"copies": 0, "positions": [], "consensus": "", "distances": [], "words": []}
        words = [s[p:p + k] for p in chain]
        cons = "".join(Counter(col).most_common(1)[0][0] for col in zip(*words))
        return {"copies": len(chain), "positions": [p + 1 for p in chain], "consensus": cons,
                "distances": [chain[i + 1] - chain[i] for i in range(len(chain) - 1)], "words": words}

    @reg("array_test", 1, 2)
    def _array_test(s, shuffles=100):
        """Is the array real, or could shuffled DNA do just as well? Compares with random shuffles."""
        s = seq_arg(s, "array_test")
        n = int_arg(shuffles, "array_test", "a number of shuffles")
        observed = len(best_array(s, 14, 100, 450, 2))
        rng, letters, best_random = random.Random(1), list(s), 0
        for _ in range(n):
            rng.shuffle(letters)
            best_random = max(best_random, len(best_array("".join(letters), 14, 100, 450, 2)))
        return {"copies": observed if observed >= 3 else 0, "best_random": best_random,
                "real": observed >= 3 and observed > best_random}

    # ---------------- genomes and genes ----------------
    @reg("upstream", 3)
    def _upstream(seq, gene, length):
        """DNA just before a gene, read in the gene's own direction (5' to 3')."""
        s = text_arg(seq, "upstream")
        start, end, strand = gene_arg(gene, "upstream")
        n = int_arg(length, "upstream", "a length")
        if strand == "-":
            return revcomp(s[end:min(len(s), end + n)].upper())
        return s[max(0, start - 1 - n):start - 1].upper()

    @reg("downstream", 3)
    def _downstream(seq, gene, length):
        """DNA just after a gene, read in the gene's own direction."""
        s = text_arg(seq, "downstream")
        start, end, strand = gene_arg(gene, "downstream")
        n = int_arg(length, "downstream", "a length")
        if strand == "-":
            return revcomp(s[max(0, start - 1 - n):start - 1].upper())
        return s[end:min(len(s), end + n)].upper()

    @reg("next_gene", 2)
    def _next_gene(genes, gene):
        """The next gene downstream on the same strand (a possible partner), or nothing."""
        if not isinstance(genes, list):
            raise EchoError("next_gene needs the list of genes first.")
        start, end, strand = gene_arg(gene, "next_gene")
        same = [g for g in genes if isinstance(g, dict) and g.get("strand") == strand and g is not gene]
        if strand == "-":
            before = [g for g in same if g["end"] < start]
            return max(before, key=lambda g: g["end"]) if before else None
        after = [g for g in same if g["start"] > end]
        return min(after, key=lambda g: g["start"]) if after else None

    def path(p):
        p = text_arg(p, "file")
        return p if os.path.isabs(p) else os.path.join(interp.base_dir, p)

    @reg("read_fasta", 1)
    def _read_fasta(p):
        try:
            with open(path(p), encoding="utf-8-sig") as f:
                text = f.read()
        except FileNotFoundError:
            raise EchoError(f'The file "{p}" does not exist.')
        records, name, parts = [], None, []
        for line in text.splitlines():
            if line.startswith(">"):
                if name is not None:
                    records.append({"name": name, "sequence": "".join(parts).upper()})
                name, parts = line[1:].strip(), []
            elif line.strip():
                parts.append(re.sub(r"\s", "", line))
        if name is not None:
            records.append({"name": name, "sequence": "".join(parts).upper()})
        return records

    @reg("write_fasta", 2)
    def _write_fasta(p, records):
        if isinstance(records, dict):
            records = [records]
        if not isinstance(records, list):
            raise EchoError("write_fasta needs a list of {name, sequence} maps.")
        out = []
        for r in records:
            if not isinstance(r, dict) or "sequence" not in r:
                raise EchoError("Each FASTA record needs a sequence, like {name: \"x\", sequence: \"ACGT\"}.")
            s = fmt(r["sequence"])
            out.append(">" + fmt(r.get("name", "sequence")))
            out += [s[i:i + 70] for i in range(0, len(s), 70)]
        with open(path(p), "w", encoding="utf-8") as f:
            f.write("\n".join(out) + "\n")

    @reg("read_genbank", 1)
    def _read_genbank(p):
        """Read a GenBank (.gb) file: id, description, sequence and its genes."""
        try:
            with open(path(p), encoding="utf-8-sig") as f:
                return parse_genbank(f.read())
        except FileNotFoundError:
            raise EchoError(f'The file "{p}" does not exist.',
                            hint="Download one with fetch_genbank(accession, email).")

    def parse_genbank(text):
        rec = {"id": "", "description": "", "length": 0, "sequence": "", "genes": []}
        lines = text.splitlines()
        i, desc, seq = 0, [], []
        while i < len(lines):
            line = lines[i]
            if line.startswith("LOCUS"):
                parts = line.split()
                rec["id"] = parts[1] if len(parts) > 1 else ""
            elif line.startswith("DEFINITION"):
                desc.append(line[12:].strip())
                while i + 1 < len(lines) and lines[i + 1].startswith(" " * 12):
                    i += 1; desc.append(lines[i].strip())
            elif line.startswith("VERSION"):
                parts = line.split()
                if len(parts) > 1: rec["id"] = parts[1]
            elif line.startswith("FEATURES"):
                i = parse_features(lines, i + 1, rec)
                continue
            elif line.startswith("ORIGIN"):
                i += 1
                while i < len(lines) and not lines[i].startswith("//"):
                    seq.append(re.sub(r"[^A-Za-z]", "", lines[i])); i += 1
                break
            i += 1
        rec["description"] = " ".join(desc).rstrip(".")
        rec["sequence"] = "".join(seq).upper()
        rec["length"] = len(rec["sequence"])
        s = rec["sequence"]
        for g in rec["genes"]:
            if not g["protein"] and s:
                dna = s[g["start"] - 1:g["end"]]
                g["protein"] = translate_seq(revcomp(dna) if g["strand"] == "-" else dna, True)
            g["length"] = len(g["protein"])
        return rec

    def parse_features(lines, i, rec):
        feats, cur = [], None
        while i < len(lines) and (lines[i].startswith(" ") or not lines[i].strip()):
            line = lines[i]
            key = line[5:21].strip()
            body = line[21:].rstrip()
            if key:
                cur = {"type": key, "loc": body, "quals": [], "in_loc": True}
                feats.append(cur)
            elif cur is not None:
                if body.startswith("/"):
                    cur["in_loc"] = False
                    cur["quals"].append(body[1:])
                elif cur["in_loc"]:
                    cur["loc"] += body.strip()
                elif cur["quals"]:
                    cur["quals"][-1] += "\n" + body.strip()
            i += 1
        for f in feats:
            if f["type"] != "CDS":
                continue
            nums = [int(n) for n in re.findall(r"\d+", f["loc"])]
            if not nums:
                continue
            q = {}
            for raw in f["quals"]:
                k, _, v = raw.partition("=")
                v = v.strip().strip('"')
                v = v.replace("\n", "") if k == "translation" else v.replace("\n", " ")
                q.setdefault(k, v)
            rec["genes"].append({
                "start": min(nums), "end": max(nums),
                "strand": "-" if f["loc"].startswith("complement") else "+",
                "product": q.get("product", q.get("note", "")),
                "locus_tag": q.get("locus_tag", q.get("gene", "")),
                "protein": q.get("translation", ""), "length": 0})
        return i

    @reg("fetch_genbank", 2)
    def _fetch_genbank(accession, email):
        """Download a genome from NCBI as a GenBank file (saved next to your program). Returns the file name."""
        acc = fmt(accession).strip()
        if not re.fullmatch(r"[A-Za-z0-9_.]+", acc):
            raise EchoError(f'"{acc}" does not look like a GenBank accession (example: MW218148.1).')
        name = acc + ".gb"
        full = path(name)
        if os.path.exists(full):
            return name
        if "@" not in fmt(email):
            raise EchoError("fetch_genbank needs your email address: NCBI asks for one with every download.")
        url = ("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?" + urllib.parse.urlencode(
            {"db": "nuccore", "id": acc, "rettype": "gbwithparts", "retmode": "text",
             "tool": "echo-lang", "email": fmt(email)}))
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                data = r.read().decode("utf-8", "replace")
        except Exception as e:
            raise EchoError(f"Could not download {acc}: {e}",
                            hint="Check your internet, or download the GenBank file by hand from NCBI.")
        if not data.startswith("LOCUS"):
            raise EchoError(f"NCBI did not send a GenBank record for {acc}.")
        with open(full, "w", encoding="utf-8") as f:
            f.write(data)
        return name
