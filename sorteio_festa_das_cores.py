"""sorteio_festa_das_cores.py

Aplicação Tkinter para realizar um sorteio "Festa das Cores".
Cada participante recebe um par (número, cor). Exibe fotos dos
participantes e resultado em uma interface com rolagem.

Requisitos:
- Python 3.8+
- Pillow (PIL) para manipulação de imagens

Uso:
Executar diretamente::
    python sorteio_festa_das_cores.py

Observações:
- A pasta 'imagens' deve estar ao lado deste arquivo e conter as fotos.
- As imagens são centralizadas, recortadas para quadrado e redimensionadas para 70x70.
"""

import sys
import random
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from PIL import Image, ImageTk


class SorteioFestaCores:
    """
    Aplicação principal que cria a interface e executa o sorteio.

    Atributos principais:
    - root: janela Tk principal.
    - cores_disponiveis: lista de cores possíveis para sorteio.
    - participantes_fotos: mapeamento nome -> Path da imagem.
    - cache_fotos: mantém referências ImageTk.PhotoImage para evitar GC.
    - widgets relacionados à animação e resultado.
    """

    def __init__(self, root: tk.Tk):
        """
        Inicializa a interface, dados e prepara a janela.

        Parâmetros:
        - root: instância tk.Tk passada pelo código de inicialização.
        """
        self.root = root
        self.root.title("Sorteio Oficial - Festa das Cores")
        self.root.geometry("600x850")
        self.root.configure(bg="#fdfdfd")

        # Tenta maximizar a janela no Windows (não crítico)
        try:
            self.root.state("zoomed")
        except Exception:
            pass

        # -----------------------------
        # Dados
        # -----------------------------
        # Lista de cores que serão sorteadas.
        self.cores_disponiveis = [
            "Preto", "Rosa", "Azul", "Verde", "Vermelho",
            "Laranja", "Lilas", "Amarelo", "Branco", "Marrom"
        ]

        # Mapeamento inicial nome -> nome do arquivo da imagem
        self.participantes_fotos = {
            "Debora Galiza": "debora_galiza.jpg",
            "Debora Contente": "debora_contente.jpg",
            "Ana Paula": "paula.jpg",
            "Ana Claudia": "claudia.jpg",
            "Darlene": "darlene.jpg"
        }

        # -----------------------------
        # Caminhos
        # -----------------------------
        # Determina a pasta base do script e cria o Path para 'imagens'.
        base_dir = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()
        self.caminho_imagens = base_dir / "imagens"

        # Substitui nomes de arquivo por Paths completos
        self.participantes_fotos = {
            nome: (self.caminho_imagens / arquivo)
            for nome, arquivo in self.participantes_fotos.items()
        }

        # Cache de imagens para prevenir coleta de lixo do Tkinter
        self.cache_fotos: list[ImageTk.PhotoImage] = []

        # Controle de animação (algumas variáveis não utilizadas extensivamente,
        # mas mantidas para possíveis evoluções)
        self._animando = False
        self._anim_after_id = None
        self._anim_inicio_ms = 0
        self._anim_duracao_ms = 5000     # 5 segundos (valor de referência)
        self._anim_intervalo_ms = 200    # intervalo entre frames
        self._anim_index = 0
        self._lista_participantes = list(self.participantes_fotos.items())

        # Monta a interface gráfica
        self.montar_interface()

    # -------------------------------------------------
    # Imagem
    # -------------------------------------------------
    def preparar_foto(self, caminho_arquivo: Path) -> ImageTk.PhotoImage:
        """
        Carrega uma imagem a partir de caminho_arquivo, corrige extensão
        se necessário, centraliza e corta para um quadrado, e redimensiona
        para 70x70 pixels.

        Retorna:
            ImageTk.PhotoImage pronto para uso em widgets Tkinter.

        Em caso de erro de leitura, retorna um placeholder cinza.
        """
        try:
            caminho_arquivo = Path(caminho_arquivo)

            # Se o arquivo informado não existir, tenta extensões comuns
            if not caminho_arquivo.exists():
                for ext in (".jpg", ".jpeg", ".png"):
                    alt = caminho_arquivo.with_suffix(ext)
                    if alt.exists():
                        caminho_arquivo = alt
                        break

            img = Image.open(caminho_arquivo).convert("RGB")

            # Corta para quadrado central
            w, h = img.size
            lado = min(w, h)
            x = (w - lado) // 2
            y = (h - lado) // 2
            img = img.crop((x, y, x + lado, y + lado))

            # Usa filtro de alta qualidade se disponível
            try:
                resample = Image.Resampling.LANCZOS
            except AttributeError:
                resample = Image.ANTIALIAS

            img = img.resize((70, 70), resample)
            return ImageTk.PhotoImage(img)

        except Exception as e:
            # Imprime aviso no console e retorna placeholder
            print(f"[AVISO] Erro ao carregar imagem '{caminho_arquivo}': {e}")
            placeholder = Image.new("RGB", (70, 70), "#d1d1d1")
            return ImageTk.PhotoImage(placeholder)

    # -------------------------------------------------
    # Interface
    # -------------------------------------------------
    def montar_interface(self) -> None:
        """
        Cria e organiza todos os widgets da janela principal:
        - Header com título
        - Botão de sorteio
        - Área com scroll que contém animação + resultados
        """
        header = tk.Frame(self.root, bg="#2c3e50", pady=20)
        header.pack(fill="x")

        tk.Label(
            header,
            text="FESTA DAS CORES",
            font=("Helvetica", 24, "bold"),
            bg="#2c3e50",
            fg="#ecf0f1"
        ).pack()

        self.btn_sortear = tk.Button(
            self.root,
            text="REALIZAR SORTEIO AGORA",
            command=self.realizar_sorteio,
            font=("Helvetica", 12, "bold"),
            bg="#27ae60",
            fg="white",
            padx=30,
            pady=12,
            relief="flat",
            cursor="hand2"
        )
        self.btn_sortear.pack(pady=20)

        self.main_container = tk.Frame(self.root, bg="#fdfdfd")
        self.main_container.pack(fill="both", expand=True, padx=20)

        # Canvas com scrollbar vertical para listar participantes e resultados
        self.canvas = tk.Canvas(self.main_container, bg="#fdfdfd", highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self.main_container, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas, bg="#fdfdfd")

        # Ajusta a região de scroll sempre que o conteúdo muda
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw", width=540)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        # Área dedicada à animação (reutilizada entre sorteios)
        self.anim_area = tk.Frame(self.scrollable_frame, bg="#fdfdfd")
        self.anim_area.pack(fill="x", pady=10)

        self.anim_img_label = tk.Label(self.anim_area, bg="#fdfdfd")
        self.anim_img_label.pack(pady=10)

        self.anim_nome_label = tk.Label(
            self.anim_area,
            text="",
            font=("Helvetica", 16, "bold"),
            bg="#fdfdfd",
            fg="#2c3e50"
        )
        self.anim_nome_label.pack(pady=5)

        self.anim_status_label = tk.Label(
            self.anim_area,
            text="",
            font=("Helvetica", 11),
            bg="#fdfdfd",
            fg="#7f8c8d"
        )
        self.anim_status_label.pack(pady=5)

        # Container para resultados (abaixo da animação)
        self.resultados_container = tk.Frame(self.scrollable_frame, bg="#fdfdfd")
        self.resultados_container.pack(fill="both", expand=True)

    # -------------------------------------------------
    # Helpers de limpeza
    # -------------------------------------------------
    def _limpar_resultados(self):
        """Remove todos os widgets filhos do container de resultados."""
        for w in self.resultados_container.winfo_children():
            w.destroy()

    # -------------------------------------------------
    # Animação (não bloqueante)
    # -------------------------------------------------
    def iniciar_animacao(self):
        """
        Inicializa variáveis de controle para uma animação de sorteio.
        Desabilita o botão de sorteio enquanto a animação estiver ativa.
        """
        if not self._lista_participantes:
            messagebox.showerror("Erro", "Não há participantes cadastrados.")
            return

        self._animando = True
        self.btn_sortear.config(state="disabled")  # evita clique duplo

        self._limpar_resultados()
        self.cache_fotos.clear()

        self.anim_status_label.config(text="Sorteando...")

        self._anim_index = 0
        # Nota: utiliza winfo_fpixels como placeholder para inicialização temporal
        self._anim_inicio_ms = self.root.winfo_fpixels("1i")

    def animacao_suspense(self):
        """
        Simula uma pequena animação de texto (suspense) no botão antes do sorteio.
        Observação: implementada de forma simples e síncrona (usa root.update()).
        """
        for i in range(10):  # 10 iterações para criar o suspense
            self.btn_sortear.config(text=f"SORTEANDO{'.' * (i % 3 + 1)}")
            self.root.update()
            self.root.after(200)  # Pausa de 200ms entre cada atualização
        self.btn_sortear.config(text="REALIZAR SORTEIO AGORA")

    def realizar_sorteio(self) -> None:
        """
        Executa o fluxo completo do sorteio:
        - Animação de suspense
        - Embaralhamento de cores e criação de pares (número, cor)
        - Validação de quantidade (erra se houver mais participantes que pares)
        - Exibição em cards com foto, nome, número e cor
        - Exibe cores que sobraram (reserva), se houver
        """
        # Executar a animação de suspense antes do sorteio
        self.animacao_suspense()

        # Limpa resultados anteriores e cache de imagens
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        self.cache_fotos.clear()

        # Gera pares de número/cor
        cores = self.cores_disponiveis.copy()
        random.shuffle(cores)

        pares = [(str(i + 1).zfill(2), cores[i]) for i in range(len(cores))]
        random.shuffle(pares)

        # Validação: se houver mais participantes que pares, aborta
        if len(self.participantes_fotos) > len(pares):
            messagebox.showerror("Erro", "Não há pares (número/cor) suficientes para todos os participantes.")
            return

        # Título da seção de resultados
        tk.Label(
            self.scrollable_frame,
            text="PARTICIPANTES E CORES",
            font=("Helvetica", 12, "bold"),
            bg="#fdfdfd",
            fg="#34495e"
        ).pack(pady=(0, 15), anchor="w")

        # Cria um "card" por participante com foto e informações
        for nome, caminho_foto in self.participantes_fotos.items():
            num, cor = pares.pop()

            card = tk.Frame(
                self.scrollable_frame,
                bg="white",
                highlightbackground="#ecf0f1",
                highlightthickness=1,
                pady=10
            )
            card.pack(fill="x", pady=5)

            img_tk = self.preparar_foto(caminho_foto)
            # Guarda referência para evitar coleta de imagem
            self.cache_fotos.append(img_tk)

            tk.Label(card, image=img_tk, bg="white").pack(side="left", padx=15)

            info_frame = tk.Frame(card, bg="white")
            info_frame.pack(side="left", fill="both", expand=True)

            tk.Label(
                info_frame,
                text=nome,
                font=("Helvetica", 14, "bold"),
                bg="white",
                fg="#2c3e50"
            ).pack(anchor="w")

            tk.Label(
                info_frame,
                text=f"NÚMERO: {num}  |  COR: {cor.upper()}",
                font=("Courier", 12, "bold"),
                bg="white",
                fg="#d35400"
            ).pack(anchor="w", pady=5)

        # Se ainda houver pares restantes, exibe como reserva
        if pares:
            tk.Label(
                self.scrollable_frame,
                text="\nCORES QUE SOBRARAM (RESERVA)",
                font=("Helvetica", 10, "bold"),
                bg="#fdfdfd",
                fg="#95a5a6"
            ).pack(pady=10, anchor="w")

            sobra_container = tk.Frame(self.scrollable_frame, bg="#f9f9f9", padx=15, pady=10)
            sobra_container.pack(fill="x")

            for num, cor in pares:
                tk.Label(
                    sobra_container,
                    text=f"• Número {num}: {cor}",
                    font=("Helvetica", 10),
                    bg="#f9f9f9",
                    fg="#7f8c8d"
                ).pack(anchor="w")


def print_exec_info():
    """
    Imprime diagnóstico simples para auxiliar no debug e confirmação
    do arquivo/ambiente em que o script está sendo executado.
    """
    try:
        script = Path(__file__).resolve()
    except Exception:
        script = Path("DESCONHECIDO")

    print("\n=== DIAGNÓSTICO DE EXECUÇÃO ===")
    print("Arquivo em execução:", script)
    print("Diretório de trabalho (cwd):", Path.cwd())
    print("Python:", sys.executable)
    print("==============================\n")


if __name__ == "__main__":
    # Diagnóstico (ajuda a confirmar que você está rodando o arquivo certo)
    print_exec_info()

    # Aviso se a pasta imagens não existir
    base_dir = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()
    pasta_imagens = base_dir / "imagens"
    if not pasta_imagens.exists():
        print(f"[AVISO] Pasta 'imagens' não encontrada em: {pasta_imagens}")

    root = tk.Tk()
    app = SorteioFestaCores(root)
    root.mainloop()
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk, Image
import random
from pathlib import Path
import sys


class SorteioFestaCores:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Sorteio Oficial - Festa das Cores")
        self.root.geometry("600x850")
        self.root.configure(bg="#fdfdfd")

        # Maximizar a janela ao iniciar (Windows)
        try:
            self.root.state("zoomed")
        except Exception:
            pass

        # -----------------------------
        # Dados
        # -----------------------------
        self.cores_disponiveis = [
            "Preto", "Rosa", "Azul", "Verde", "Vermelho",
            "Laranja", "Lilas", "Amarelo", "Branco", "Marrom"
        ]

        self.participantes_fotos = {
            "Debora Galiza": "debora_galiza.jpg",
            "Debora Contente": "debora_contente.jpg",
            "Ana Paula": "paula.jpg",
            "Ana Claudia": "claudia.jpg",
            "Darlene": "darlene.jpg"
        }

        # -----------------------------
        # Caminhos
        # -----------------------------
        base_dir = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()
        self.caminho_imagens = base_dir / "imagens"

        self.participantes_fotos = {
            nome: (self.caminho_imagens / arquivo)
            for nome, arquivo in self.participantes_fotos.items()
        }

        # Cache de imagens
        self.cache_fotos: list[ImageTk.PhotoImage] = []

        # Controle de animação
        self._animando = False
        self._anim_after_id = None
        self._anim_inicio_ms = 0
        self._anim_duracao_ms = 5000     # 5 segundos
        self._anim_intervalo_ms = 200    # troca a cada 200ms
        self._anim_index = 0
        self._lista_participantes = list(self.participantes_fotos.items())

        self.montar_interface()

    # -------------------------------------------------
    # Imagem
    # -------------------------------------------------
    def preparar_foto(self, caminho_arquivo: Path) -> ImageTk.PhotoImage:
        """Carrega, corta para quadrado e redimensiona para 70x70."""
        try:
            caminho_arquivo = Path(caminho_arquivo)

            if not caminho_arquivo.exists():
                for ext in (".jpg", ".jpeg", ".png"):
                    alt = caminho_arquivo.with_suffix(ext)
                    if alt.exists():
                        caminho_arquivo = alt
                        break

            img = Image.open(caminho_arquivo).convert("RGB")

            w, h = img.size
            lado = min(w, h)
            x = (w - lado) // 2
            y = (h - lado) // 2
            img = img.crop((x, y, x + lado, y + lado))

            try:
                resample = Image.Resampling.LANCZOS
            except AttributeError:
                resample = Image.ANTIALIAS

            img = img.resize((70, 70), resample)
            return ImageTk.PhotoImage(img)

        except Exception as e:
            print(f"[AVISO] Erro ao carregar imagem '{caminho_arquivo}': {e}")
            placeholder = Image.new("RGB", (70, 70), "#d1d1d1")
            return ImageTk.PhotoImage(placeholder)

    # -------------------------------------------------
    # Interface
    # -------------------------------------------------
    def montar_interface(self) -> None:
        header = tk.Frame(self.root, bg="#2c3e50", pady=20)
        header.pack(fill="x")

        tk.Label(
            header,
            text="FESTA DAS CORES",
            font=("Helvetica", 24, "bold"),
            bg="#2c3e50",
            fg="#ecf0f1"
        ).pack()

        self.btn_sortear = tk.Button(
            self.root,
            text="REALIZAR SORTEIO AGORA",
            command=self.realizar_sorteio,
            font=("Helvetica", 12, "bold"),
            bg="#27ae60",
            fg="white",
            padx=30,
            pady=12,
            relief="flat",
            cursor="hand2"
        )
        self.btn_sortear.pack(pady=20)

        self.main_container = tk.Frame(self.root, bg="#fdfdfd")
        self.main_container.pack(fill="both", expand=True, padx=20)

        self.canvas = tk.Canvas(self.main_container, bg="#fdfdfd", highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self.main_container, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas, bg="#fdfdfd")

        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw", width=540)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        # Área dedicada à animação (reutiliza widgets, não destrói tudo)
        self.anim_area = tk.Frame(self.scrollable_frame, bg="#fdfdfd")
        self.anim_area.pack(fill="x", pady=10)

        self.anim_img_label = tk.Label(self.anim_area, bg="#fdfdfd")
        self.anim_img_label.pack(pady=10)

        self.anim_nome_label = tk.Label(
            self.anim_area,
            text="",
            font=("Helvetica", 16, "bold"),
            bg="#fdfdfd",
            fg="#2c3e50"
        )
        self.anim_nome_label.pack(pady=5)

        self.anim_status_label = tk.Label(
            self.anim_area,
            text="",
            font=("Helvetica", 11),
            bg="#fdfdfd",
            fg="#7f8c8d"
        )
        self.anim_status_label.pack(pady=5)

        # Container para resultados (abaixo da animação)
        self.resultados_container = tk.Frame(self.scrollable_frame, bg="#fdfdfd")
        self.resultados_container.pack(fill="both", expand=True)

    # -------------------------------------------------
    # Helpers de limpeza
    # -------------------------------------------------
    def _limpar_resultados(self):
        for w in self.resultados_container.winfo_children():
            w.destroy()

    # -------------------------------------------------
    # Animação (não bloqueante)
    # -------------------------------------------------
    def iniciar_animacao(self):
        if not self._lista_participantes:
            messagebox.showerror("Erro", "Não há participantes cadastrados.")
            return

        self._animando = True
        self.btn_sortear.config(state="disabled")  # evita clique duplo

        self._limpar_resultados()
        self.cache_fotos.clear()

        self.anim_status_label.config(text="Sorteando...")

        self._anim_index = 0
        self._anim_inicio_ms = self.root.winfo_fpixels("1i")

    def animacao_suspense(self):
        """Animação de suspense antes de apresentar o resultado."""
        for i in range(10):  # 10 iterações para criar o suspense
            self.btn_sortear.config(text=f"SORTEANDO{'.' * (i % 3 + 1)}")
            self.root.update()
            self.root.after(200)  # Pausa de 200ms entre cada atualização
        self.btn_sortear.config(text="REALIZAR SORTEIO AGORA")

    def realizar_sorteio(self) -> None:
        """Realiza o sorteio dos participantes e exibe os resultados."""
        # Executar a animação de suspense antes do sorteio
        self.animacao_suspense()

        # Limpa resultados anteriores
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        self.cache_fotos.clear()

        # Cria pares (número, cor)
        cores = self.cores_disponiveis.copy()
        random.shuffle(cores)

        pares = [(str(i + 1).zfill(2), cores[i]) for i in range(len(cores))]
        random.shuffle(pares)

        # Validação de quantidade
        if len(self.participantes_fotos) > len(pares):
            messagebox.showerror("Erro", "Não há pares (número/cor) suficientes para todos os participantes.")
            return

        # Título
        tk.Label(
            self.scrollable_frame,
            text="PARTICIPANTES E CORES",
            font=("Helvetica", 12, "bold"),
            bg="#fdfdfd",
            fg="#34495e"
        ).pack(pady=(0, 15), anchor="w")

        # Cards
        for nome, caminho_foto in self.participantes_fotos.items():
            num, cor = pares.pop()

            card = tk.Frame(
                self.scrollable_frame,
                bg="white",
                highlightbackground="#ecf0f1",
                highlightthickness=1,
                pady=10
            )
            card.pack(fill="x", pady=5)

            img_tk = self.preparar_foto(caminho_foto)
            self.cache_fotos.append(img_tk)

            tk.Label(card, image=img_tk, bg="white").pack(side="left", padx=15)

            info_frame = tk.Frame(card, bg="white")
            info_frame.pack(side="left", fill="both", expand=True)

            tk.Label(
                info_frame,
                text=nome,
                font=("Helvetica", 14, "bold"),
                bg="white",
                fg="#2c3e50"
            ).pack(anchor="w")

            tk.Label(
                info_frame,
                text=f"NÚMERO: {num}  |  COR: {cor.upper()}",
                font=("Courier", 12, "bold"),
                bg="white",
                fg="#d35400"
            ).pack(anchor="w", pady=5)

        # Sobras
        if pares:
            tk.Label(
                self.scrollable_frame,
                text="\nCORES QUE SOBRARAM (RESERVA)",
                font=("Helvetica", 10, "bold"),
                bg="#fdfdfd",
                fg="#95a5a6"
            ).pack(pady=10, anchor="w")

            sobra_container = tk.Frame(self.scrollable_frame, bg="#f9f9f9", padx=15, pady=10)
            sobra_container.pack(fill="x")

            for num, cor in pares:
                tk.Label(
                    sobra_container,
                    text=f"• Número {num}: {cor}",
                    font=("Helvetica", 10),
                    bg="#f9f9f9",
                    fg="#7f8c8d"
                ).pack(anchor="w")

def print_exec_info():
    """Imprime informações para garantir que você está executando o arquivo correto."""
    try:
        script = Path(__file__).resolve()
    except Exception:
        script = Path("DESCONHECIDO")

    print("\n=== DIAGNÓSTICO DE EXECUÇÃO ===")
    print("Arquivo em execução:", script)
    print("Diretório de trabalho (cwd):", Path.cwd())
    print("Python:", sys.executable)
    print("==============================\n")


if __name__ == "__main__":
    # Diagnóstico (ajuda a confirmar que você está rodando o arquivo certo)
    print_exec_info()

    # Aviso se a pasta imagens não existir
    base_dir = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()
    pasta_imagens = base_dir / "imagens"
    if not pasta_imagens.exists():
        print(f"[AVISO] Pasta 'imagens' não encontrada em: {pasta_imagens}")

    root = tk.Tk()
    app = SorteioFestaCores(root)
    root.mainloop()

