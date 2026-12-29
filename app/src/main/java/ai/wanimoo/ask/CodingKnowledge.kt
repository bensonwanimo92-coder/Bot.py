package ai.wanimoo.ask

/**
 * Offline coding knowledge fallback for cases where the experimental checkpoint
 * cannot produce a readable answer. This is deliberately transparent: it does
 * not pretend that a rule-based answer came from the trained neural model.
 */
internal object CodingKnowledge {
    fun answer(question: String): String? {
        val q = question.lowercase().trim()
        if (q.isBlank()) return null

        val language = when {
            "kotlin" in q -> "kotlin"
            "javascript" in q || " js " in " $q " -> "javascript"
            "java" in q -> "java"
            "html" in q -> "html"
            "sql" in q -> "sql"
            "c++" in q -> "c++"
            "python" in q || "py " in q -> "python"
            else -> "python"
        }

        if (listOf("add two numbers", "sum of two", "addition program", "add numbers").any { it in q }) {
            return when (language) {
                "kotlin" -> "Kotlin example:\n\n```kotlin\nfun add(a: Int, b: Int): Int = a + b\n\nfun main() {\n    println(add(4, 6)) // 10\n}\n```\n\nThe add function receives two integers and returns their sum."
                "javascript" -> "JavaScript example:\n\n```javascript\nfunction add(a, b) {\n  return a + b;\n}\nconsole.log(add(4, 6)); // 10\n```\n\nThe function returns the sum; console.log displays it."
                "java" -> "Java example:\n\n```java\npublic class Main {\n    static int add(int a, int b) { return a + b; }\n    public static void main(String[] args) {\n        System.out.println(add(4, 6));\n    }\n}\n```\n\nExpected output: 10."
                else -> "Python example:\n\n```python\ndef add(a, b):\n    return a + b\n\nprint(add(4, 6))  # 10\n```\n\nThe function receives two values, adds them, and returns the result."
            }
        }

        if (listOf("what is programming", "what is coding", "explain programming", "how does coding work").any { it in q }) {
            return "Programming is the process of writing instructions that a computer can execute to solve a problem. A typical cycle is: understand the task, design steps (an algorithm), write code in a language, run it, test the result, and fix errors. Example in Python:\\n\\n```python\\nname = input(\"What is your name? \")\\nprint(f\"Hello, {name}!\")\\n```\\n\\nThe program reads input, stores it in a variable, and prints a response."
        }
        if (listOf("what is python", "python language", "learn python").any { it in q }) {
            return "Python is a general-purpose programming language known for readable syntax. It is used in automation, web backends, data analysis, AI, and scripting. Example:\\n\\n```python\\nmessage = \"Hello, Wanimo!\"\\nprint(message)\\n```\\n\\nRun it with: python filename.py"
        }
        if (listOf("what is a variable", "variables", "define variable").any { it in q }) {
            return "A variable is a named reference used to store a value so a program can use or change it. Example in Python:\n\n```python\nname = \"Wanimo\"\nage = 20\nprint(name, age)\n```\n\nHere, name refers to text and age refers to an integer. In typed languages such as Kotlin or Java, the type is declared or inferred."
        }
        if (listOf("what is a function", "functions", "define function").any { it in q }) {
            return "A function is a reusable block of code that can accept inputs (parameters) and return a result. Example:\n\n```python\ndef square(number):\n    return number * number\n\nprint(square(5))  # 25\n```\n\nCall square with a value; the return statement sends the result back to the caller."
        }
        if (listOf("what is a loop", "loops", "for loop", "while loop").any { it in q }) {
            return "A loop repeats instructions. A for loop is useful when iterating over a sequence; a while loop repeats while a condition remains true. Example:\n\n```python\nfor number in range(1, 4):\n    print(number)\n```\n\nOutput: 1, 2, 3. Make sure a while-loop condition eventually becomes false to avoid an infinite loop."
        }
        if (listOf("what is an array", "arrays", "list in python").any { it in q }) {
            return "An array or list stores multiple values in an ordered collection. Python example:\n\n```python\nfruits = [\"mango\", \"orange\", \"banana\"]\nprint(fruits[0])  # mango\nfruits.append(\"apple\")\n```\n\nIndexes start at zero in Python. Use a list when you need a resizable collection."
        }
        if (listOf("what is a class", "classes", "object oriented").any { it in q }) {
            return "A class defines the data and behaviour that its objects share. An object is an instance of a class. Python example:\n\n```python\nclass Person:\n    def __init__(self, name):\n        self.name = name\n\n    def greet(self):\n        return f\"Hello, {self.name}\"\n\nperson = Person(\"Wanimo\")\nprint(person.greet())\n```"
        }
        if (listOf("what is recursion", "recursive function", "recursion").any { it in q }) {
            return "Recursion is when a function calls itself to solve a smaller version of a problem. It needs a base case to stop. Example:\n\n```python\ndef factorial(n):\n    if n <= 1:       # base case\n        return 1\n    return n * factorial(n - 1)\n\nprint(factorial(5))  # 120\n```\n\nWithout a reachable base case, recursion can continue until the call stack overflows."
        }
        if (listOf("what is an api", "what are apis", "api").any { it == q || it in q }) {
            return "An API (Application Programming Interface) is a defined way for software components to communicate. For example, an Android app can send an HTTPS request to a server API; the server processes it and returns data, often as JSON. An API contract defines endpoints, inputs, authentication, and response formats."
        }
        if (listOf("debug", "fix this error", "why is my code", "exception", "stack trace").any { it in q }) {
            return "I can help debug it, but I need the exact error and the relevant code. Please paste: (1) the full error/stack trace, (2) the function or file around the failing line, and (3) what you expected versus what happened. I will identify the likely cause and propose a testable correction."
        }
        if (listOf("what is sql", "sql query", "select statement").any { it in q }) {
            return "SQL is used to query and modify relational databases. Example:\n\n```sql\nSELECT name, email\nFROM users\nWHERE active = TRUE\nORDER BY name;\n```\n\nThis selects the name and email of active users and sorts the results by name. Use parameterized queries for values supplied by users."
        }
        if (listOf("what is html", "html page", "basic html").any { it in q }) {
            return "HTML defines the structure of a web page. A minimal document is:\n\n```html\n<!doctype html>\n<html lang=\"en\">\n<head>\n  <meta charset=\"utf-8\">\n  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n  <title>My page</title>\n</head>\n<body>\n  <h1>Hello</h1>\n  <p>My first page.</p>\n</body>\n</html>\n```\n\nUse CSS for presentation and JavaScript for interactive behaviour."
        }
        if (listOf("what is async", "asynchronous", "coroutine", "thread").any { it in q }) {
            return "Asynchronous programming lets a program start work that may take time (such as a network request) without blocking the main UI thread. In Android, use Kotlin coroutines with lifecycle-aware scopes; update UI state on the main dispatcher and do blocking I/O on Dispatchers.IO."
        }
        if (listOf("what is git", "git commit", "git branch", "version control").any { it in q }) {
            return "Git is a distributed version-control system. A common safe workflow is:\n\n```bash\ngit status\ngit switch -c feature/my-change\n# edit files and run tests\ngit add .\ngit commit -m \"Describe the change\"\n```\n\nA branch isolates work; a commit records a snapshot. Review changes before merging."
        }
        return null
    }
}
