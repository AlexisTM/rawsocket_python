import setuptools

with open("README.md", encoding="utf-8") as fh:
    long_description = fh.read()

setuptools.setup(
    name="rawsocketpy",
    version="0.5.0",
    description="This library allows you to implement a custom layer 2 communication using raw sockets in Python 3, synchronous and asynchronous, with and without callbacks.",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/AlexisTM/rawsocket_python",
    author="AlexisTM",
    author_email="alexis.paques@gmail.com",
    license="MIT",
    packages=["rawsocketpy"],
    python_requires=">=3.9",
    install_requires=["psutil; sys_platform == 'win32'"],
    extras_require={"gevent": ["gevent"]},
    classifiers=[
        "Programming Language :: Python :: 3",
        "Development Status :: 4 - Beta",
        "License :: OSI Approved :: MIT License",
        "Operating System :: POSIX :: Linux",
        "Operating System :: Microsoft :: Windows",
        "Topic :: Internet",
        "Topic :: System :: Networking",
        "Topic :: System :: Networking :: Monitoring",
    ],
    zip_safe=False,
)
