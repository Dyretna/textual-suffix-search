# Suffix Search with SkiplistSSet

A small project taken from Pat Morin's *Open Data Structures*.

## Exercise description (4.14).

Using an SSet as your underlying structure, design and implement an application that reads a (large) text file and allows you to search, interactively, for any substring contained in the text. As the user types their query, a matching part of the text (if any) should appear as a result.

- **Hint 1:** Every substring is a prefix of some suffix, so it suffices to store all suffixes of the text file.

- **Hint 2:** Any suffix can be represented compactly as a single integer indicating where the suffix begins in the text.

Test your application on some large texts, such as some of the books available at Project Gutenberg [1]. If done correctly, your applications will be very responsive; there should be no noticeable lag between typing keystrokes and seeing the results.
