from setuptools import setup, find_packages

setup(
    name='ailang-compiler',
    version='0.3.5',
    description='AI-first domain-specific language and compiler for LLM inference and edge AI',
    author='Brian LeBlanc',
    url='https://github.com/jarvis22jarvis/ailang-community-hub',
    license='Apache 2.0',
    packages=find_packages(),
    python_requires='>=3.9',
    install_requires=[
        'pydantic>=2.0.0',
        'pyyaml>=6.0',
        'click>=8.0.0',
        'openai>=1.0.0',
        'anthropic>=0.7.0',
        'ollama>=0.0.11',
        'pylspclient>=0.1.2',
        'jsonrpc>=1.14.0',
    ],
    extras_require={
        'speech': ['openai-whisper>=20230314', 'pyttsx3>=2.90'],
        'dev': ['pytest>=7.4.0', 'pytest-cov>=4.1.0', 'black>=23.0.0', 'flake8>=6.0.0', 'mypy>=1.0.0'],
    },
    entry_points={
        'console_scripts': [
            'ailang=compiler.ailang_compiler:main',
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
