# Avisos de terceiros · FileOrganizer 0.1.0 para Windows x64

O arquivo `LICENSE` na raiz do pacote contém a licença MIT do código do FileOrganizer. Esta pasta reúne os avisos dos componentes distribuídos com a versão portátil.

| Componente distribuído | Versão e aviso aplicável |
| --- | --- |
| CPython e biblioteca padrão | 3.14.10. `CPython.txt` preserva a PSF License e os avisos da distribuição oficial, incluindo libffi 3.4.4. [Distribuição oficial](https://www.python.org/downloads/release/python-31410/) · [Inventário SPDX do instalador x64](https://www.python.org/ftp/python/3.14.10/python-3.14.10-amd64.exe.spdx.json) |
| Tcl, Tk e LibTomMath | Tcl 9.0.4.0 e Tk 9.0.4.1, conforme o inventário do CPython. `Tcl.txt` e `Tk.txt` preservam os termos do pacote binário do CPython. `LibTomMath.txt` contém os termos da biblioteca incluída com Tcl. |
| zlib, zlib-ng e zlib do bootloader | zlib 1.3.2 em `zlib1.dll` e no bootloader, zlib-ng 2.2.4 no CPython. Textos em `zlib.txt`, `zlib-ng.txt` e `PyInstaller-zlib.txt`. |
| mpdecimal | 4.0.0, incluído em `_decimal.pyd`. Aviso BSD em `mpdecimal.txt`. |
| HACL* | Revisão `8ba599b2f6c9701b3dc961db895b0856a2210f76`, incluída nos módulos de hash do CPython. `HACL-Star-vendored.txt` preserva os avisos MIT dos arquivos incorporados pelo CPython e as atribuições dos cabeçalhos de suporte sob Apache 2.0 e MIT. `HACL-Star.txt` contém o texto Apache 2.0 do projeto original. |
| Unicode Character Database | 16.0.0, incorporada na biblioteca padrão. A atribuição da versão e os termos Unicode estão em `Unicode-16.0.0-ReadMe.txt` e `Unicode-License.txt`. |
| macholib | 1.0, incorporado em `ctypes` pelo CPython. Atribuição e escolha entre MIT e PSF em `macholib.txt`. O texto PSF está em `CPython.txt`. |
| CustomTkinter | 5.2.2, incluindo o tema e a fonte de formas. Texto MIT do wheel em `customtkinter-LICENSE`. |
| Roboto Regular e Medium | 2.137. Copyright 2011 Google Inc. All Rights Reserved. Licença Apache 2.0 e atribuição em `Roboto.txt` e `packaging-LICENSE.APACHE`. |
| darkdetect e packaging | 0.8.0 e 26.4. Os arquivos `darkdetect-LICENSE` e `packaging-LICENSE*` são os textos dos wheels distribuídos. |
| PyInstaller | 6.22.3. GPL-2.0-or-later com exceção para o bootloader. Os hooks de runtime incluídos usam Apache 2.0. Consulte `pyinstaller-COPYING.txt` e `packaging-LICENSE.APACHE`. |

O [Microsoft Visual C++ Redistributable v14 x64](https://learn.microsoft.com/pt-br/cpp/windows/latest-supported-vc-redist/) é um pré-requisito fornecido pela Microsoft.

Ferramentas usadas apenas para compilar ou testar ficam no ambiente de desenvolvimento. As referências de versão dos componentes nativos vêm do inventário do CPython e dos binários e fontes das versões indicadas.
