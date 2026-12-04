# MY LANGUAGE — the Echo manual

Echo is your own programming language. You write English-like words in a text file, and Echo runs them.
It lives only on your laptop. Nothing is sent anywhere.

---

## 1. Where to start (do these in order)

1. **Double-click `START_HERE.bat`.** A menu opens. Press `2` and play with the calculator. Press `Q` to leave.
2. **Do the lessons**, one per day or faster. In the menu press `8`, then type a number like `01`.
   Or open the `lessons` folder in VS Code and read them — every lesson has notes inside it.
3. **Change a lesson and run it again.** Each lesson ends with an EXERCISE. That is how you learn.
4. **Look at `programs`** (calculator, games, to-do list) and **`demos`**. Read the code, then change it.
5. **Write your own file.** See section 2.

The order of lessons:

| # | Lesson | You learn |
|---|---|---|
| 01 | first_program | `show`, notes |
| 02 | variables | `let`, `set`, boxes inside text |
| 03 | asking | `ask ... into`, `number()` |
| 04 | decisions | `when / otherwise`, comparing, `and / or / not` |
| 05 | loops | `repeat`, `while`, `for each`, `stop`, `skip` |
| 06 | lists | `add`, `remove`, positions, `sort`, `sum` |
| 07 | maps | labelled data like `{name: "Reno"}` |
| 08 | functions | `define`, `give`, default values |
| 09 | text_tools | `upper`, `split`, `replace`, `contains` |
| 10 | errors | `try / on error`, `fail`, `expect` |
| 11 | files | `read_file`, `write_file`, JSON |
| 12 | modules | `use "file.echo"` |
| 13 | cyber_basics | hashing, base64, tokens, password strength |

---

## 2. How to code (in VS Code)

1. Open VS Code → **File → Open Folder** → choose this `my language` folder.
2. Make a new file, for example `programs/mine.echo`. The name must end in **`.echo`**.
3. Type your code. Example:
   ```
   ask "Your name? " into name
   show "Hello {name}!"
   ```
4. Save (Ctrl+S).
5. Run it, any one of these ways:
   - drag `mine.echo` onto **`RUN_any_file.bat`**, or
   - in the VS Code terminal: `python "%USERPROFILE%\OneDrive\Documents\css class tvm\echo-lang\ec.py" programs\mine.echo`
6. Something wrong? Echo tells you the **line number** and a hint. Fix that line and run again.

Colours in VS Code: copy the folder `vscode-echo` (inside `echo-lang`) to `%USERPROFILE%\.vscode\extensions\echo-lang` and restart VS Code.

---

## 3. The rules (read once)

- One statement per line. A block (`when`, `repeat`, `define` ...) is closed with **`end`**.
- Indent the inside of a block by 2 spaces. It makes it readable (Echo does not need it).
- Notes: a line starting with `#`, or `note ...` at the start of a line. `#` also works after code.
- Text goes in double quotes: `"hello"`. Inside text, `{ }` calculates: `"2+3 is {2 + 3}"`.
- Counting starts at **0** for lists: the first item is `list[0]`, the last is `list[-1]`.
- Words are lowercase. Names can have letters, numbers and `_`, and cannot start with a number.

---

## 4. What is what — every word

### Boxes and values
| Write | Meaning |
|---|---|
| `let x be 5` | make a new box |
| `set x to x + 1` | change a box that exists |
| `ask "Q? " into x` | read from the keyboard (always text) |
| `show a, b` | print on screen |
| `yes` `no` `nothing` | true, false, empty |
| `[1, 2, 3]` | list |
| `{name: "Reno", age: 19}` | map (labelled boxes) |

### Maths
`+ - * / % ^` and brackets. `%` is the remainder, `^` is power. `"ab" * 3` → `ababab`.

### Comparing
| Write | Meaning |
|---|---|
| `a is b` | equal |
| `a is not b` | different |
| `a is more than b` | bigger |
| `a is less than b` | smaller |
| `a is at least b` | bigger or equal |
| `a is at most b` | smaller or equal |
| `x contains y` / `y in x` | inside text, list or map |
| `and` `or` `not` | combine conditions |

Empty text, empty list, `0`, `no` and `nothing` count as false. Everything else is true.

### Decisions
```
when score is at least 90
  show "A"
otherwise when score is at least 60
  show "B"
otherwise
  show "try again"
end
```

### Loops
```
repeat 3 times ... end
while n is less than 10 ... end
for each item in list ... end
for each i, item in list ... end          # i = position (0, 1, 2 ...)
for each key, value in map ... end
for each i from 1 to 10 ... end           # includes 10
for each i from 10 to 0 step -5 ... end
stop                                      # leave the loop
skip                                      # next round
```

### Lists and maps
```
add 40 to list          remove 20 from list         set list[0] to 99
set person.age to 20    remove "age" from person    person.name   person["name"]
```

### Functions
```
define greet(name, greeting: "Hello")
  give greeting + ", " + name
end
show greet("Reno")
```
`give` hands back the answer. A function can call itself. You can pass a function to `map(fn, list)`, `filter(fn, list)`, `reduce(fn, list, start)`, `sort(list, fn)`.

### Errors
```
try
  ...risky code...
on error as e
  show "problem:", e
end
fail "my own error message"
```

### Using other files
```
use "modules/mathtools.echo"        # then: mathtools.square(5)
use "modules/mathtools.echo" as m   # then: m.square(5)
```

### Reserved words (cannot be box names)
`show let set ask when otherwise end repeat while for define give stop skip try fail use and or not is yes no nothing`

---

## 5. The built-in tools (call them like `upper("hi")`)

| Group | Tools |
|---|---|
| Basics | `text` `number` `type` `length` `expect` `exit` |
| Maths | `round` `floor` `ceil` `sqrt` `abs` `min` `max` `sum` `random(a, b)` |
| Text | `upper` `lower` `title` `trim` `split` `join` `replace` `starts_with` `ends_with` `find` `lines` `matches` |
| Lists | `numbers` `sort` `reverse` `unique` `first` `last` `slice` `map` `filter` `reduce` `copy` |
| Maps | `keys` `values` `has` |
| Time | `now` `today` `clock` `sleep` |
| Files / data | `read_file` `write_file` `append_file` `file_exists` `list_files` `delete_file` `to_json` `from_json` |
| Cyber (learning) | `sha256` `sha1` `md5` `hmac_sha256` `file_hash` `base64_encode` `base64_decode` `token` `password_strength` `port_open` |
| System | `env` |

Notes: `numbers(5)` → `[1,2,3,4,5]`. `slice(x, a, b)` takes positions a up to b-1. Files are found next to the program you run.
`port_open` only checks your own machine (`127.0.0.1`). Only test things you own or have written permission to test.

---

## 6. Make it yours — your own words

Open `my_words.txt` (inside `echo-lang`, next to `ec.py`) and add lines like:
```
ciao = exit
print = show
if = when
```
Save and run again. Both words work afterwards. One word per side. You can also place a `my_words.txt` next to a single program to change words only for that program.
The calculator and games have a line `let quit_word be "ciao"` near the top — change that word to anything you like.

---

## 7. What is in this folder

| Folder / file | What |
|---|---|
| `START_HERE.bat` | the menu |
| `RUN_any_file.bat` | drag an `.echo` file on it to run it |
| `lessons/` | 13 lessons with exercises |
| `programs/` | calculator, guessing game, rock-paper-scissors, quiz, to-do list, password checker, file fingerprint |
| `demos/` | small showcases: primes, fibonacci, fizzbuzz, word counter, log analyzer, hashing ... |
| `MANUAL.md` | this page |

The engine itself (the part that understands Echo) is in `Documents\css class tvm\echo-lang`. Do not paste commands into `ec.py`.

---

## 8. If something goes wrong

| You see | Do this |
|---|---|
| `I do not understand the character "\"` at `echo>` | you typed a Windows command inside Echo. Type `exit`, then use the menu |
| `This block ... is missing its end` | a `when`/`repeat`/`define` has no `end`; look at the line number it names |
| `I do not know the name ...` | spelling mistake, or the box was never made with `let` |
| `... needs a list, but got a function` | the order is `map(function, list)` |
| a black window flashes and closes | Python is not installed or not on PATH; run `python --version` in a terminal |

---

## 9. What next

- Write your own small tool every week: a unit converter, a study timer, a flash-card quiz.
- Learn the same ideas in Python (the `python learning` folder) — they are the same ideas with different words.
- Ask Claude to add the next features: **classes** (`blueprint`), a faster engine, and screens/buttons for an Android app.

---

## 10. New in Echo 0.3

| Write | Meaning |
|---|---|
| `increase x by 2` / `decrease x by 2` | add to / take from a box (`increase x` adds 1) |
| `repeat until x is 10 ... end` | loop until the condition becomes true |
| `repeat forever ... end` | loop until `stop` |
| `unless x is 0 ... otherwise ... end` | opposite of `when` |
| `blueprint Name(field1, field2: default) ... end` | your own type of thing (like a class) |

```
blueprint Primer(name, sequence)
  define tm()
    give melting_temp(me.sequence)
  end
end
let p be Primer("Fwd-1", "ATGCGTACGTTAGC")
show p.name, p.tm()
```
Inside a blueprint's functions, `me` is the thing itself. A function called `start()` runs automatically when a thing is made.
New reserved words: `unless`, `blueprint`. See lesson 14.

### Better melting temperature (Tm)
`melting_temp(seq)` now uses the **nearest-neighbor method** (SantaLucia 1998, with salt correction) — the same science that primer-design tools use. It matches Biopython's result.
- `melting_temp(seq)` — 50 mM salt, 250 nM primer (typical PCR)
- `melting_temp(seq, 50, 500)` — your own salt (mM) and primer amount (nM)
- `melting_temp_basic(seq)` — the old simple school formula, for comparison
