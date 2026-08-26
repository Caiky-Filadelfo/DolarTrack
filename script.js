/* ============================================================
   CONFIGURAÇÃO
   ============================================================ */
const API_URL = "http://127.0.0.1:5000/api";

let graficoCambio = null;
let diasSelecionados = 30;

/* ============================================================
   ELEMENTOS DO DOM
   ============================================================ */
const telaLogin = document.getElementById("tela-login");
const telaDashboard = document.getElementById("tela-dashboard");
const formLogin = document.getElementById("form-login");
const inputNome = document.getElementById("input-nome");
const loginErro = document.getElementById("login-erro");
const saudacaoNome = document.getElementById("saudacao-nome");
const botaoAtualizar = document.getElementById("botao-atualizar");
const statusMensagem = document.getElementById("status-mensagem");
const filtroPeriodo = document.getElementById("filtro-periodo");

/* ============================================================
   INICIALIZAÇÃO — decide se mostra login ou dashboard direto
   ============================================================ */
async function iniciar() {
  try {
    const resposta = await fetch(`${API_URL}/usuario/atual`);
    const usuario = await resposta.json();

    if (usuario && usuario.nome) {
      entrarNoDashboard(usuario.nome);
    }
  } catch (erro) {
    // Se o servidor ainda não estiver rodando, apenas fica na tela de login.
    console.warn("Não foi possível checar usuário atual:", erro);
  }
}

/* ============================================================
   LOGIN
   ============================================================ */
formLogin.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const nome = inputNome.value.trim();

  if (!nome) return;

  loginErro.textContent = "";

  try {
    const resposta = await fetch(`${API_URL}/usuario`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ nome }),
    });

    if (!resposta.ok) {
      throw new Error("Não foi possível salvar seu nome.");
    }

    const usuario = await resposta.json();
    entrarNoDashboard(usuario.nome);
  } catch (erro) {
    loginErro.textContent = "Não foi possível conectar ao servidor. Ele está rodando (python app.py)?";
    console.error(erro);
  }
});

function entrarNoDashboard(nome) {
  saudacaoNome.textContent = nome;
  telaLogin.classList.add("oculto");
  telaDashboard.classList.remove("oculto");
  carregarTudo();
}

/* ============================================================
   CARREGAMENTO DOS DADOS
   ============================================================ */
async function carregarTudo() {
  await Promise.all([
    carregarValorAtual(),
    carregarEstatisticas(),
    carregarSerieETabela(),
  ]);
}

async function carregarValorAtual() {
  try {
    const resposta = await fetch(`${API_URL}/serie/atual`);
    if (!resposta.ok) {
      document.getElementById("valor-atual").textContent = "sem dados";
      document.getElementById("valor-data").textContent = "rode o pipeline para popular o banco";
      return;
    }

    const dados = await resposta.json();
    document.getElementById("valor-atual").textContent = dados.valor.toFixed(4);
    document.getElementById("valor-data").textContent = `Referente a ${formatarData(dados.data_referencia)}`;

    const elVariacao = document.getElementById("valor-variacao");
    if (dados.variacao_diaria !== null && dados.variacao_diaria !== undefined) {
      const subiu = dados.variacao_diaria >= 0;
      elVariacao.textContent = `${subiu ? "▲" : "▼"} ${Math.abs(dados.variacao_diaria).toFixed(4)}`;
      elVariacao.className = `valor-variacao ${subiu ? "subiu" : "desceu"}`;
    } else {
      elVariacao.textContent = "";
    }
  } catch (erro) {
    console.error("Erro ao carregar valor atual:", erro);
  }
}

async function carregarEstatisticas() {
  try {
    const resposta = await fetch(`${API_URL}/serie/estatisticas`);
    const dados = await resposta.json();

    document.getElementById("stat-minimo").textContent = dados.minimo ? dados.minimo.toFixed(4) : "—";
    document.getElementById("stat-maximo").textContent = dados.maximo ? dados.maximo.toFixed(4) : "—";
    document.getElementById("stat-media").textContent = dados.media ? dados.media.toFixed(4) : "—";
    document.getElementById("stat-dias").textContent = dados.total_dias ?? "—";
  } catch (erro) {
    console.error("Erro ao carregar estatísticas:", erro);
  }
}

async function carregarSerieETabela() {
  try {
    const resposta = await fetch(`${API_URL}/serie?dias=${diasSelecionados}`);
    const dados = await resposta.json();

    preencherTicker(dados);
    preencherTabela(dados);
    desenharGrafico(dados);
  } catch (erro) {
    console.error("Erro ao carregar série:", erro);
  }
}

/* ============================================================
   PREENCHIMENTO DA UI
   ============================================================ */
function preencherTicker(dados) {
  const container = document.getElementById("ticker-conteudo");
  const ultimos = dados.slice(-12);

  if (ultimos.length === 0) {
    container.innerHTML = "<span>sem dados no período — rode o pipeline</span>";
    return;
  }

  // Duplica a lista para o efeito de rolagem contínua parecer sem cortes.
  const itens = [...ultimos, ...ultimos].map((linha) => {
    const subiu = (linha.variacao_diaria ?? 0) >= 0;
    return `<span class="${subiu ? "subiu" : "desceu"}">${formatarData(linha.data_referencia)} · R$ ${linha.valor.toFixed(4)}</span>`;
  });

  container.innerHTML = itens.join("");
}

function preencherTabela(dados) {
  const corpo = document.getElementById("tabela-corpo");
  corpo.innerHTML = "";

  const invertido = [...dados].reverse(); // mais recente primeiro

  invertido.forEach((linha, indice) => {
    const subiu = (linha.variacao_diaria ?? 0) >= 0;
    const variacaoTexto = linha.variacao_diaria !== null && linha.variacao_diaria !== undefined
      ? `${subiu ? "+" : ""}${linha.variacao_diaria.toFixed(4)}`
      : "—";

    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${String(indice + 1).padStart(3, "0")}</td>
      <td>${formatarData(linha.data_referencia)}</td>
      <td>R$ ${linha.valor.toFixed(4)}</td>
      <td class="${subiu ? "subiu" : "desceu"}">${variacaoTexto}</td>
      <td>${linha.media_movel_7d ? linha.media_movel_7d.toFixed(4) : "—"}</td>
    `;
    corpo.appendChild(tr);
  });
}

function desenharGrafico(dados) {
  const contexto = document.getElementById("grafico-cambio").getContext("2d");

  const rotulos = dados.map((linha) => formatarData(linha.data_referencia));
  const valores = dados.map((linha) => linha.valor);
  const media7d = dados.map((linha) => linha.media_movel_7d);

  if (graficoCambio) {
    graficoCambio.destroy();
  }

  graficoCambio = new Chart(contexto, {
    type: "line",
    data: {
      labels: rotulos,
      datasets: [
        {
          label: "Dólar",
          data: valores,
          borderColor: "#C9A227",
          backgroundColor: "rgba(201, 162, 39, 0.08)",
          borderWidth: 2,
          pointRadius: 0,
          tension: 0.25,
          fill: true,
        },
        {
          label: "Média móvel 7d",
          data: media7d,
          borderColor: "#8B94A8",
          borderWidth: 1.5,
          borderDash: [4, 4],
          pointRadius: 0,
          tension: 0.25,
          fill: false,
        },
      ],
    },
    options: {
      responsive: true,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: {
          labels: { color: "#8B94A8", font: { family: "IBM Plex Mono", size: 11 } },
        },
      },
      scales: {
        x: {
          grid: { color: "rgba(237,233,224,0.06)" },
          ticks: { color: "#8B94A8", font: { family: "IBM Plex Mono", size: 10 }, maxTicksLimit: 8 },
        },
        y: {
          grid: { color: "rgba(237,233,224,0.06)" },
          ticks: { color: "#8B94A8", font: { family: "IBM Plex Mono", size: 10 } },
        },
      },
    },
  });
}

/* ============================================================
   INTERAÇÕES
   ============================================================ */
filtroPeriodo.addEventListener("click", (evento) => {
  const botao = evento.target.closest(".filtro-botao");
  if (!botao) return;

  document.querySelectorAll(".filtro-botao").forEach((b) => b.classList.remove("filtro-ativo"));
  botao.classList.add("filtro-ativo");

  diasSelecionados = Number(botao.dataset.dias);
  carregarSerieETabela();
});

botaoAtualizar.addEventListener("click", async () => {
  botaoAtualizar.classList.add("girando");
  botaoAtualizar.disabled = true;
  statusMensagem.textContent = "Buscando dados novos na API do Bacen...";

  try {
    const resposta = await fetch(`${API_URL}/pipeline/executar`, { method: "POST" });
    const dados = await resposta.json();

    if (dados.status === "sucesso") {
      statusMensagem.textContent = `Atualizado — ${dados.registros_tratados} registros processados.`;
      await carregarTudo();
    } else {
      statusMensagem.textContent = `Erro: ${dados.mensagem}`;
    }
  } catch (erro) {
    statusMensagem.textContent = "Não foi possível falar com o servidor.";
    console.error(erro);
  } finally {
    botaoAtualizar.classList.remove("girando");
    botaoAtualizar.disabled = false;
  }
});

/* ============================================================
   UTILITÁRIOS
   ============================================================ */
function formatarData(dataIso) {
  // dataIso vem como "2026-08-14"
  const [ano, mes, dia] = dataIso.split("-");
  return `${dia}/${mes}`;
}

/* ============================================================
   START
   ============================================================ */
iniciar();
