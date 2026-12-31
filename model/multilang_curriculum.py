"""Build a small, reviewed multilingual coding seed set for Wanimo.

This is a starter curriculum, not a substitute for large-scale code pretraining.
Each language has train and held-out validation examples. The corpus uses explicit
language tags so the existing byte tokenizer can learn language boundaries.
"""
from __future__ import annotations
import json
from pathlib import Path

LANGUAGES = {
"python": [
("functions","Write a function that returns the larger of two numbers.","def maximum(a, b):\n    return a if a >= b else b"),
("lists","Return a new list containing only even integers.","def even_numbers(values):\n    return [value for value in values if value % 2 == 0]"),
("strings","Count the vowels in a string, ignoring case.","def count_vowels(text):\n    return sum(char.lower() in 'aeiou' for char in text)"),
("dictionaries","Count how often each item occurs in a list.","def frequencies(items):\n    counts = {}\n    for item in items:\n        counts[item] = counts.get(item, 0) + 1\n    return counts"),
("sorting","Return the three largest values in descending order.","def top_three(values):\n    return sorted(values, reverse=True)[:3]"),
("errors","Parse an integer and return None when the input is invalid.","def parse_number(text):\n    try:\n        return int(text)\n    except ValueError:\n        return None"),
("classes","Create a class with a name and a method that greets.","class Greeter:\n    def __init__(self, name):\n        self.name = name\n    def greet(self):\n        return f'Hello, {self.name}!'"),
("testing","Write an assertion for a function add that adds two numbers.","assert add(2, 3) == 5"),
("recursion","Write a recursive factorial function with input validation.","def factorial(n):\n    if n < 0:\n        raise ValueError('n must be non-negative')\n    if n <= 1:\n        return 1\n    return n * factorial(n - 1)"),
("search","Implement linear search and return -1 when absent.","def linear_search(items, target):\n    for index, item in enumerate(items):\n        if item == target:\n            return index\n    return -1"),
("files","Read a UTF-8 text file safely using pathlib.","from pathlib import Path\ncontent = Path('notes.txt').read_text(encoding='utf-8')"),
("debugging","Why does a loop over range(len(items) + 1) often fail when indexing items?","The final index equals len(items), which is outside the valid range. Use range(len(items)) or iterate directly over the items."),
],
"javascript": [
("functions","Write a function that returns the larger of two numbers.","function maximum(a, b) {\n  return a >= b ? a : b;\n}"),
("arrays","Return a new array containing only even numbers.","function evenNumbers(values) {\n  return values.filter(value => value % 2 === 0);\n}"),
("strings","Count vowels in a string, ignoring case.","function countVowels(text) {\n  return [...text.toLowerCase()].filter(ch => 'aeiou'.includes(ch)).length;\n}"),
("objects","Count item frequencies in an array.","function frequencies(items) {\n  const counts = {};\n  for (const item of items) counts[item] = (counts[item] ?? 0) + 1;\n  return counts;\n}"),
("sorting","Return the three largest numbers without mutating the input.","function topThree(values) {\n  return [...values].sort((a, b) => b - a).slice(0, 3);\n}"),
("async","Fetch JSON and report HTTP errors.","async function getJson(url) {\n  const response = await fetch(url);\n  if (!response.ok) throw new Error('HTTP ' + response.status);\n  return response.json();\n}"),
("classes","Define a Greeter class with a greet method.","class Greeter {\n  constructor(name) { this.name = name; }\n  greet() { return 'Hello, ' + this.name + '!'; }\n}"),
("testing","Check that add(2, 3) returns 5 using a strict assertion.","if (add(2, 3) !== 5) throw new Error('add test failed');"),
("search","Implement linear search and return -1 when absent.","function linearSearch(items, target) {\n  for (let i = 0; i < items.length; i++) if (items[i] === target) return i;\n  return -1;\n}"),
("debugging","Why can sort() give the wrong numeric order on an array?","By default, Array.prototype.sort compares values as strings. Supply a numeric comparator such as (a, b) => a - b."),
("validation","Reject a non-finite number with a clear error.","function requireFinite(value) {\n  if (!Number.isFinite(value)) throw new TypeError('Expected a finite number');\n  return value;\n}"),
("promises","Explain why await is used inside an async function.","await pauses that async function until the promise settles and gives its fulfilled value, while allowing the surrounding event loop to continue."),
],
"java": [
("functions","Write a static method that returns the larger of two integers.","static int maximum(int a, int b) {\n    return Math.max(a, b);\n}"),
("arrays","Return the sum of an integer array.","static int sum(int[] values) {\n    int total = 0;\n    for (int value : values) total += value;\n    return total;\n}"),
("strings","Reverse a string using StringBuilder.","static String reverse(String text) {\n    return new StringBuilder(text).reverse().toString();\n}"),
("collections","Return even numbers from a list using streams.","static List<Integer> evens(List<Integer> values) {\n    return values.stream().filter(n -> n % 2 == 0).toList();\n}"),
("maps","Count item frequencies in a list.","static Map<String, Integer> frequencies(List<String> items) {\n    Map<String, Integer> counts = new HashMap<>();\n    for (String item : items) counts.merge(item, 1, Integer::sum);\n    return counts;\n}"),
("classes","Create a Greeter class with an immutable name.","final class Greeter {\n    private final String name;\n    Greeter(String name) { this.name = name; }\n    String greet() { return \"Hello, \" + name + \"!\"; }\n}"),
("errors","Parse an integer and handle invalid input.","static Optional<Integer> parseInt(String text) {\n    try { return Optional.of(Integer.parseInt(text)); }\n    catch (NumberFormatException ex) { return Optional.empty(); }\n}"),
("testing","Write a JUnit assertion that add(2, 3) equals 5.","assertEquals(5, Calculator.add(2, 3));"),
("search","Implement linear search and return -1 when absent.","static int linearSearch(int[] values, int target) {\n    for (int i = 0; i < values.length; i++) if (values[i] == target) return i;\n    return -1;\n}"),
("debugging","Why should strings be compared with equals rather than ==?","== compares object references for objects. equals compares string contents, which is normally the intended comparison."),
("nulls","What does Optional represent?","Optional represents a value that may be present or absent and makes that possibility explicit in an API."),
("complexity","What is the time complexity of one pass through an array?","O(n), because the number of operations grows linearly with the array length."),
],
"kotlin": [
("functions","Write a function that returns the larger of two integers.","fun maximum(a: Int, b: Int): Int = maxOf(a, b)"),
("lists","Return even integers from a list.","fun evenNumbers(values: List<Int>): List<Int> = values.filter { it % 2 == 0 }"),
("strings","Reverse a string.","fun reverseText(text: String): String = text.reversed()"),
("maps","Count item frequencies in a list.","fun frequencies(items: List<String>): Map<String, Int> = items.groupingBy { it }.eachCount()"),
("nulls","Return a trimmed string or null when the input is null or blank.","fun cleanName(value: String?): String? = value?.trim()?.takeIf { it.isNotEmpty() }"),
("classes","Create a data class for a user with id and name.","data class User(val id: Long, val name: String)"),
("errors","Parse an integer safely, returning null on failure.","fun parseIntOrNull(text: String): Int? = text.toIntOrNull()"),
("testing","Write a Kotlin test assertion that add(2, 3) equals 5.","assertEquals(5, add(2, 3))"),
("search","Find the index of a target or return -1.","fun indexOf(values: List<Int>, target: Int): Int = values.indexOf(target)"),
("coroutines","What does suspend mean on a Kotlin function?","A suspend function can pause without blocking its thread and can be called from a coroutine or another suspend function."),
("collections","Create a list of squares from 1 through 5.","val squares = (1..5).map { it * it }"),
("debugging","Why can a nullable Kotlin value not be used as a non-null value directly?","Kotlin requires an explicit null check, safe call, Elvis fallback, or other proof before a nullable value is used as non-null."),
],
"cpp": [
("functions","Write a function that returns the larger of two integers.","int maximum(int a, int b) {\n    return (a > b) ? a : b;\n}"),
("vectors","Return a vector containing only even integers.","std::vector<int> even_numbers(const std::vector<int>& values) {\n    std::vector<int> result;\n    for (int value : values) if (value % 2 == 0) result.push_back(value);\n    return result;\n}"),
("strings","Reverse a string in place.","void reverse_text(std::string& text) {\n    std::reverse(text.begin(), text.end());\n}"),
("maps","Count frequencies of integers in a vector.","std::unordered_map<int, int> frequencies(const std::vector<int>& values) {\n    std::unordered_map<int, int> counts;\n    for (int value : values) ++counts[value];\n    return counts;\n}"),
("classes","Define a simple class that stores a name.","class Greeter {\npublic:\n    explicit Greeter(std::string name) : name_(std::move(name)) {}\n    std::string greet() const { return \"Hello, \" + name_ + \"!\"; }\nprivate:\n    std::string name_;\n};"),
("memory","Why prefer std::unique_ptr to owning a raw pointer?","std::unique_ptr expresses single ownership and automatically releases the object when the owner is destroyed, reducing leaks."),
("errors","What does std::vector::at do when an index is out of range?","It throws std::out_of_range, unlike operator[] which does not perform bounds checking."),
("testing","Write a basic assertion that add(2, 3) equals 5.","assert(add(2, 3) == 5);"),
("search","Implement linear search over a vector and return -1 when absent.","int linear_search(const std::vector<int>& values, int target) {\n    for (std::size_t i = 0; i < values.size(); ++i) if (values[i] == target) return static_cast<int>(i);\n    return -1;\n}"),
("debugging","Why is returning a reference to a local variable unsafe?","The local variable is destroyed when the function returns, so the reference dangles and using it causes undefined behavior."),
("complexity","What is the average lookup complexity of unordered_map?","Average lookup is O(1), though worst-case lookup can be O(n)."),
("const","What does const after a member function declaration mean?","It promises that the member function will not modify the observable state of the object through this."),
],
"dart": [
("functions","Write a function that returns the larger of two integers.","int maximum(int a, int b) => a >= b ? a : b;"),
("lists","Return even numbers from a list.","List<int> evenNumbers(List<int> values) => values.where((n) => n.isEven).toList();"),
("strings","Reverse a string by Unicode code points.","String reverseText(String text) => String.fromCharCodes(text.runes.toList().reversed);"),
("maps","Count frequencies of strings in a list.","Map<String, int> frequencies(List<String> items) {\n  final counts = <String, int>{};\n  for (final item in items) { counts[item] = (counts[item] ?? 0) + 1; }\n  return counts;\n}"),
("classes","Create a Greeter class with a final name.","class Greeter {\n  final String name;\n  Greeter(this.name);\n  String greet() => 'Hello, $name!';\n}"),
("nulls","Return a trimmed string or null for blank input.","String? cleanName(String? value) {\n  final cleaned = value?.trim();\n  return (cleaned == null || cleaned.isEmpty) ? null : cleaned;\n}"),
("async","Write an async function that returns a string after awaiting a future.","Future<String> message() async {\n  await Future<void>.delayed(const Duration(milliseconds: 10));\n  return 'ready';\n}"),
("errors","Parse an integer safely.","int? parseIntOrNull(String text) => int.tryParse(text);"),
("testing","Write a Dart test expectation that add(2, 3) equals 5.","expect(add(2, 3), equals(5));"),
("search","Find a target in a list and return its index.","int findIndex(List<int> values, int target) => values.indexOf(target);"),
("collections","Create a map from names to their string lengths.","final lengths = {for (final name in names) name: name.length};"),
("debugging","Why should a Future be awaited or returned from an async function?","Otherwise the function may finish before the asynchronous operation completes, and errors or results may be lost by the caller."),
],
}

VALIDATION_TOPICS = {"testing", "debugging", "complexity", "memory", "nulls", "coroutines", "async", "const", "errors"}

def build(output_dir: str) -> tuple[Path, Path, Path]:
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    train_path, val_path = root / "multilang_train.jsonl", root / "multilang_validation.jsonl"
    counts = {}
    with train_path.open("w", encoding="utf-8") as train, val_path.open("w", encoding="utf-8") as val:
        for language, examples in LANGUAGES.items():
            counts[language] = {"train": 0, "validation": 0}
            for topic, prompt, answer in examples:
                record = {"text": f"### Language: {language}\n### Topic: {topic}\nQuestion: {prompt}\nAnswer:\n{answer}\n"}
                target = val if topic in VALIDATION_TOPICS else train
                target.write(json.dumps(record, ensure_ascii=False) + "\n")
                counts[language]["validation" if target is val else "train"] += 1
    manifest = root / "multilang_manifest.json"
    manifest.write_text(json.dumps({
        "languages": list(LANGUAGES),
        "counts": counts,
        "total_examples": sum(v["train"] + v["validation"] for v in counts.values()),
        "validation_policy": "held-out topics; not used for gradient updates",
        "notice": "Hand-reviewed starter examples; expand with licensed, quality-filtered corpora before claiming broad language proficiency."
    }, indent=2), encoding="utf-8")
    return train_path, val_path, manifest

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="data/multilang")
    args = parser.parse_args()
    train, validation, manifest = build(args.output)
    print(manifest.read_text(encoding="utf-8"))
