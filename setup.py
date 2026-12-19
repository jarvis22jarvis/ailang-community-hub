from setuptools import setup, find_packages

setup(
    name='asra-compiler',
    version='0.3.5',
    description='AI-first domain-specific language and compiler for LLM inference and edge AI',
    author='Brian LeBlanc',
    url='https://github.com/jarvis22jarvis/ailang-community-hub',
    license='Apache 2.0',
    packages=find_packages(),
    python_requires='>=3.9',
    # The compiler itself imports only pyparsing (plus stdlib).
    # pp.PyparsingDeprecationWarning exists from pyparsing 3.3.2;
    # older releases crash on import.
    install_requires=[
        'pyparsing>=3.3.2',
    ],
    extras_require={
        # Generated Python bindings use pydantic at runtime.
        'runtime': ['pydantic>=2.0.0'],
        'llm': ['openai>=1.0.0', 'anthropic>=0.7.0', 'ollama>=0.0.11'],
        'lsp': ['pylspclient>=0.1.2', 'jsonrpc>=1.14.0'],
        'speech': ['openai-whisper>=20230314', 'pyttsx3>=2.90'],
        'dev': ['pytest>=7.4.0', 'pytest-cov>=4.1.0', 'black>=23.0.0', 'flake8>=6.0.0', 'mypy>=1.0.0', 'pydantic>=2.0.0'],
    },
    entry_points={
        'console_scripts': [
            'asra=compiler.asra_compiler:main',
        ],
    },
    classifiers=[
        'Development Status :: 4 - Beta',
        'Intended Audience :: Developers',
        'License :: OSI Approved :: Apache Software License',
        'Programming Language :: Python :: 3.9',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'Topic :: Software Development :: Compilers',
        'Topic :: Software Development :: Libraries :: Python Modules',
    ],
)
