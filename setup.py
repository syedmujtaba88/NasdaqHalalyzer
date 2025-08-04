#!/usr/bin/env python3
"""
Setup script for NasdaqHalalyzer package installation.
This is a fallback for systems that don't support pyproject.toml
"""

from setuptools import setup, find_packages
from pathlib import Path

# Read the contents of README file
this_directory = Path(__file__).parent
long_description = (this_directory / "README.md").read_text(encoding="utf-8")

# Read requirements
requirements = []
try:
    with open("requirements.txt", "r", encoding="utf-8") as f:
        requirements = [line.strip() for line in f if line.strip() and not line.startswith("#")]
except FileNotFoundError:
    pass

setup(
    name="nasdaqhalalyzer",
    version="1.0.0",
    author="NasdaqHalalyzer Team",
    author_email="info@nasdaqhalalyzer.com",
    description="NASDAQ Stock Analysis Platform",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/nasdaqhalalyzer/nasdaqhalalyzer",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Financial and Insurance Industry",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: Python :: 3.13",
        "Topic :: Office/Business :: Financial",
        "Topic :: Office/Business :: Financial :: Investment",
        "Topic :: Software Development :: Libraries :: Python Modules",
    ],
    python_requires=">=3.9",
    install_requires=requirements,
    extras_require={
        "dev": [
            "pytest>=7.4.3",
            "pytest-asyncio>=0.21.1",
            "pytest-cov>=4.1.0",
            "black>=23.11.0",
            "flake8>=6.1.0",
            "mypy>=1.7.1",
            "isort>=5.12.0",
            "pre-commit>=3.6.0",
        ],
        "visualization": [
            "matplotlib>=3.8.2",
            "seaborn>=0.13.0",
            "plotly>=5.17.0",
        ],
        "notebook": [
            "jupyter>=1.0.0",
            "ipykernel>=6.26.0",
            "jupyterlab>=4.0.8",
        ],
    },
    entry_points={
        "console_scripts": [
            "nasdaqhalalyzer=nasdaqhalalyzer.cli:main",
        ],
    },
    include_package_data=True,
    zip_safe=False,
)
