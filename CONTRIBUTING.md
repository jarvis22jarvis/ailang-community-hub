# Contributing to .ailang Community Hub

Thank you for your interest in contributing to the `.ailang` project! We welcome contributions of all kinds—whether it's bug fixes, documentation, examples, or new features.

---

## 📋 Code of Conduct

We're committed to providing a welcoming and respectful environment for all contributors. Please read our [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md) before participating.

**TL;DR:**
- ✅ Be respectful and inclusive
- ✅ Collaborate constructively
- ✅ Celebrate diverse perspectives
- ❌ No harassment, discrimination, or hostility

---

## 🚀 Getting Started

### 1. Fork & Clone

```bash
# Fork the repository on GitHub
# Then clone your fork
git clone https://github.com/jarvis22jarvis/ailang-community-hub.git
cd ailang-community-hub

# Add upstream remote
git remote add upstream https://github.com/jarvis22jarvis/ailang-community-hub.git
```

### 2. Create a Feature Branch

```bash
git checkout -b feature/your-feature-name
```

Use descriptive branch names:
- `feature/voice-tts-integration`
- `docs/deployment-guide`
- `fix/parser-edge-case`
- `example/llm-rag-pattern`

### 3. Make Your Changes

Follow the Quick Start in [README.md](./README.md) for local testing.

### 4. Commit with Conventional Commits

```bash
# Format: type(scope): description
git commit -m "feat(examples): add RAG integration pattern"
git commit -m "docs(deployment): update K8s guide"
git commit -m "fix(compiler): handle edge case in parser"
```

**Types:** `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`

### 5. Push & Open a Pull Request

```bash
git push origin feature/your-feature-name
```

Then open a PR on GitHub.

---

## 📝 Types of Contributions

### 🐛 **Bug Reports & Fixes**

**Found a bug?**
1. Check [existing issues](https://github.com/jarvis22jarvis/ailang-community-hub/issues) first
2. Open a new issue with:
   - Clear description of the problem
   - Steps to reproduce
   - Expected vs actual behavior
   - Environment details (OS, Python version, etc.)
   - Minimal reproducible example

**Fixing a bug?**
1. Reference the issue number in your PR
2. Add test cases that would fail before your fix
3. Ensure all tests pass: `pytest tests/`

### ✨ **Features & Enhancements**

**Have an idea?**
1. Open a discussion or issue first (let's chat!)
2. Describe the use case and benefits
3. Discuss implementation approach

**Building a feature?**
1. Update documentation as you code
2. Add examples and tests
3. Ensure backward compatibility
4. Update the CHANGELOG

### 📚 **Documentation**

Documentation improvements are **highly valued**! Examples:
- Fixing typos or unclear sections
- Adding code examples
- Creating tutorials
- Improving API docs
- Adding deployment guides

**Documentation PR Process:**
1. Edit `.md` files directly
2. Use clear, conversational language
3. Add code blocks with syntax highlighting
4. Include links to related docs
5. Preview locally before submitting

### 🎓 **Examples & Tutorials**

Contribute working code examples:
- **LLM integrations** (OpenAI, Anthropic, Ollama patterns)
- **Deployment templates** (Docker, K8s, Serverless)
- **GPU optimization** (memory tuning guides)
- **Voice/speech workflows** (STT/TTS patterns)
- **Multi-language FFI** (Python/TypeScript/Go examples)

**Example Quality Checklist:**
- ✅ Code is well-commented
- ✅ Dependencies are clearly listed
- ✅ Works on target hardware (8GB GPU or less)
- ✅ Includes expected output/results
- ✅ Has usage instructions

### 🧪 **Tests & Benchmarks**

We need rigorous testing:
- Unit tests for new features
- Integration tests for end-to-end workflows
- Performance benchmarks for latency-sensitive code
- Regression tests to prevent future breakage

```bash
# Run all tests
pytest tests/

# Run specific test file
pytest tests/test_ailang_compiler.py

# Run with coverage
pytest --cov=ailang tests/

```

---

## 🎯 Contribution Ideas

### 🟢 **Good First Issues**
- Documentation improvements
- Example code with clear use cases
- Test coverage for existing features
- Fixing typos and formatting

**[Browse Good First Issues →](https://github.com/jarvis22jarvis/ailang-community-hub/labels/good%20first%20issue)**

### 🟡 **Medium Difficulty**
- New integration patterns
- Deployment templates
- Performance optimizations
- Bug fixes with complex changes

### 🔴 **Advanced**
- Language features
- Compiler optimizations
- IDE plugin development

---

## 📋 PR Review Process

### What We Look For
1. ✅ **Code Quality** - Readable, maintainable, follows style guide
2. ✅ **Tests** - New features include tests, all tests pass
3. ✅ **Documentation** - Changes are documented clearly
4. ✅ **Performance** - No regressions in latency/memory
5. ✅ **Scope** - PR focuses on one thing (not too broad)

### Review Timeline
- **Small PRs** (< 100 lines): 1-2 days
- **Medium PRs** (100-500 lines): 2-5 days
- **Large PRs** (> 500 lines): 5-10 days

### Feedback Loop
- Reviewers will provide constructive feedback
- You can request changes in review
- Push new commits to address feedback
- Once approved, we'll merge!

---

## 🛠️ Development Setup

### Prerequisites
- Python 3.8+ (for compiler)
- Node.js 16+ (for tooling)
- Git
- 8GB+ RAM recommended

### Setup Steps

```bash
# Clone repository
git clone https://github.com/jarvis22jarvis/ailang-community-hub.git
cd ailang-community-hub

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements-dev.txt

# Run tests
pytest tests/

# Run linter
flake8 ailang/ tests/

# Format code
black ailang/ tests/
```


---

## 📖 Style Guide

### Python
```python
# Follow PEP 8
# Use type hints
def parse_ailang_file(path: str) -> AST:
    """Parse an .ailang file and return AST."""
    pass

# Docstrings (Google style)
def compile_to_python(spec: Spec) -> str:
    """Compile .ailang specification to Python code.
    
    Args:
        spec: The .ailang specification to compile.
        
    Returns:
        Generated Python code as string.
        
    Raises:
        CompileError: If spec is invalid.
    """
    pass
```

### Markdown
```markdown
# Use H1 for main title
## Use H2 for sections
### Use H3 for subsections

**Bold for emphasis**
`inline code for symbols`

# Code blocks with language
\`\`\`python
# Highlighted code
\`\`\`
```

### Git Commits
```
feat(compiler): add support for new decorator syntax

This commit adds support for the @ai_function decorator syntax,
enabling more concise prompt definition. Includes parser changes
and comprehensive test coverage.

Fixes #123
```

---

## 🔍 Quality Standards

### Tests Required
- Minimum 80% code coverage for new features
- All existing tests must pass
- No performance regressions

### Documentation Required
- Docstrings for all public functions
- README updates if adding features
- Examples for complex functionality
- CHANGELOG entry

### Code Review Checklist
- [ ] Follows style guide
- [ ] All tests pass
- [ ] Documentation updated
- [ ] No hardcoded values/secrets
- [ ] Error handling is appropriate
- [ ] Performance acceptable

---

## 🤝 Community Guidelines

### Be Respectful
- Assume good intent
- Be constructive in feedback
- Welcome different perspectives
- Use inclusive language

### Ask for Help
- Not sure how to implement something? Ask!
- Stuck on a problem? Reach out!
- Want feedback on an idea? Let's discuss!

**Where to Ask:**
- **[GitHub Discussions](https://github.com/jarvis22jarvis/ailang-community-hub/discussions)** - Design questions
- **[GitHub Issues](https://github.com/jarvis22jarvis/ailang-community-hub/issues)** - Bug reports

---

## 🎉 Recognition

We celebrate our contributors! When your PR is merged:

- ✅ Your name appears in the merged PR
- ✅ You get a contributor badge on your GitHub profile
- ✅ Your work is featured in release notes
- ✅ You earn "contributor" status (future perks TBD)

---

## 📚 Additional Resources


---

## ❓ Questions?

- **GitHub Discussions** - [Ask the community](https://github.com/jarvis22jarvis/ailang-community-hub/discussions)

---

## 🙏 Thank You!

Thank you for contributing to `.ailang`! Your efforts make this project better for everyone.

**Happy coding! 🚀**

