# How Echo works (read the code in this order)

    your .echo text
         |  lexer.py        splits it into tokens
         v
    tokens   show  "hi"  +  2
         |  parser.py       builds a tree that captures structure and priority
         v
    tree     ("show", [ ("bin", "+", "hi", 2) ])
         |  interpreter.py  walks the tree and does the work
         v
    output

See each stage on any program:

    python ec.py --tokens examples\01_hello.echo
    python ec.py --ast    examples\01_hello.echo

## Stage 1: the lexer (echo/lexer.py)
Uses one regular expression to cut the text into NUM, STR, NAME, OP and NEWLINE tokens. It also skips comments and tracks line numbers so errors can point at the right line.

## Stage 2: the parser (echo/parser.py)
A *recursive descent* parser: one small function per grammar rule. Operator priority comes from the order the functions call each other:

    expr -> or -> and -> not -> comparison -> addition -> multiplication -> unary -> power -> postfix -> primary

So `2 + 3 * 4` parses `3 * 4` deeper in the tree, and it runs first. Statements are the `s_xxx` methods: `s_when`, `s_repeat`, `s_define`...

## Stage 3: the interpreter (echo/interpreter.py)
A *tree-walking* interpreter. For each tree node kind there is a method: `x_xxx` runs a statement, `e_xxx` calculates an expression.
- **Environments (Env)** hold variables. A function call creates a new Env whose parent is where the function was defined: that is what makes closures work.
- **Return / Stop / Skip** are Python exceptions used to jump out of nested code, the simplest way to do `give`, `stop` and `skip`.
- Errors are `EchoError`s carrying a line number and a hint.

## Stage 4: the standard library (echo/stdlib.py)
Each built-in is a Python function registered under an Echo name. This is where Echo touches the real world: files, hashing, sockets.

## Things to try (this is how you learn)
1. Add a new word: `unless` (the opposite of `when`). Add `s_unless` to the parser, reuse `x_when`.
2. Add a built-in `shout(text)`.
3. Make `show` print in colour.
4. Add `+=` : `set x to x + 1` could also be `increase x by 1`.
5. Add a `blueprint` (class) keyword.

## The biology library (echo/biolib.py)
Every biology word is a normal built-in, registered the same way as the ones in stdlib.py. The interpreter loads both when it starts. To add your own word, copy one of the `@reg(...)` blocks in biolib.py.
