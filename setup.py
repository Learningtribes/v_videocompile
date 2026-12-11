
from setuptools import setup

def readme():
    with open('README.md') as f:
        return f.read()

setup(
    name='v_videocompile',
    version='0.2',
    description='Script to compile video tools for VEDA machines',
    url='http://github.com/edx/v_videocompile',
    author="edX",
    author_email="oscm@edx.org",
    license="GNU",
    packages=['v_videocompile'],
    python_requires='>=3.13',
    include_package_data=True,
    install_requires=[
        'PyYAML==6.0.3',
        ],
    data_files=['build_repos.yaml'],
    scripts=['bin/v_videocompile'],
    zip_safe=False
    )
