# Avisos de terceiros · FileOrganizer 0.1.0 para Windows x64

O arquivo `LICENSE` na raiz do pacote contém a licença MIT do código do FileOrganizer. Esta pasta reúne os avisos dos componentes distribuídos com a versão portátil.

| Componente distribuído | Versão e aviso aplicável |
| --- | --- |
| CPython e biblioteca padrão | 3.14.3. `CPython.txt` preserva a PSF License e os avisos da distribuição oficial, incluindo bzip2 1.0.8 e libffi 3.4.4. [Distribuição oficial](https://www.python.org/downloads/release/python-3143/) · [Inventário SPDX do instalador x64](https://www.python.org/ftp/python/3.14.3/python-3.14.3-amd64.exe.spdx.json) |
| Tcl e Tk | 8.6.15. `Tcl.txt` e `Tk.txt` preservam os respectivos termos. |
| OpenSSL | 3.0.18, em `libcrypto-3.dll` e `libssl-3.dll`. Apache 2.0 em `OpenSSL-LICENSE.txt`. [Código-fonte da versão](https://github.com/openssl/openssl/tree/openssl-3.0.18) |
| zlib, zlib-ng e zlib do bootloader | zlib 1.3.1 em `zlib1.dll`, zlib-ng 2.2.4 no CPython e zlib 1.3.2 no bootloader. Textos em `zlib.txt`, `zlib-ng.txt` e `PyInstaller-zlib.txt`. |
| mpdecimal | 4.0.0, incluído em `_decimal.pyd`. Aviso BSD em `mpdecimal.txt`. |
| liblzma | 5.2.5, incluída em `_lzma.pyd`. Os termos de domínio público da biblioteca constam de `XZ-Utils.txt`. |
| Zstandard | 1.5.7, incluído em `_zstd.pyd`. Aviso BSD em `Zstandard.txt`. |
| HACL* | Revisão `8ba599b2f6c9701b3dc961db895b0856a2210f76`, incluída nos módulos de hash do CPython. `HACL-Star-vendored.txt` preserva os avisos MIT dos arquivos incorporados pelo CPython e as atribuições dos cabeçalhos de suporte sob Apache 2.0 e MIT. `HACL-Star.txt` contém o texto Apache 2.0 do projeto original. |
| Unicode Character Database | 16.0.0, incorporada na biblioteca padrão. A atribuição da versão e os termos Unicode estão em `Unicode-16.0.0-ReadMe.txt` e `Unicode-License.txt`. |
| macholib | 1.0, incorporado em `ctypes` pelo CPython. Atribuição e escolha entre MIT e PSF em `macholib.txt`. O texto PSF está em `CPython.txt`. |
| CustomTkinter | 5.2.2, incluindo o tema e a fonte de formas. Texto MIT do wheel em `customtkinter-LICENSE`. |
| Roboto Regular e Medium | 2.137. Copyright 2011 Google Inc. All Rights Reserved. Licença Apache 2.0 e atribuição em `Roboto.txt` e `packaging-LICENSE.APACHE`. |
| darkdetect e packaging | 0.8.0 e 26.4. Os arquivos `darkdetect-LICENSE` e `packaging-LICENSE*` são os textos dos wheels distribuídos. |
| PyInstaller | 6.22.3. GPL-2.0-or-later com exceção para o bootloader. Os hooks de runtime incluídos usam Apache 2.0. Consulte `pyinstaller-COPYING.txt` e `packaging-LICENSE.APACHE`. |
| Microsoft Visual C++ Runtime | 14.42.34438.0, nos arquivos `VCRUNTIME140.dll` e `VCRUNTIME140_1.dll` da distribuição oficial do CPython. Consulte `Microsoft-Visual-C-Runtime-2015-2022.docx`, a [lista de arquivos redistribuíveis](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution) e as [condições de redistribuição da Microsoft](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files). |

Ferramentas usadas apenas para compilar ou testar ficam no ambiente de desenvolvimento. As referências de versão dos componentes nativos vêm do inventário do CPython e dos binários e fontes das versões indicadas.
