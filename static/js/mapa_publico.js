/**
 * Mapa Público Interativo — Conexão Comunitária (Feira de Santana - BA)
 * Renderiza pins categorizados por cobertura territorial e sincroniza filtros dinâmicos.
 */
(function () {
  function escapeHtml(str) {
    if (!str) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function criarIconePin(corHex, desassistido) {
    var classePulso = desassistido ? "pin-pulse" : "";
    var html =
      '<div class="' +
      classePulso +
      '" style="width:34px;height:34px;display:flex;align-items:center;justify-content:center;">' +
      '<div style="width:28px;height:28px;border-radius:9999px;background:' +
      corHex +
      ';border:3px solid #ffffff;box-shadow:0 6px 14px rgba(0,0,0,0.28);display:flex;align-items:center;justify-content:center;">' +
      '<span style="width:8px;height:8px;border-radius:9999px;background:#ffffff;display:block;"></span>' +
      "</div></div>";

    return L.divIcon({
      className: "conexao-custom-pin",
      html: html,
      iconSize: [34, 34],
      iconAnchor: [17, 17],
      popupAnchor: [0, -16],
    });
  }

  function montarPopupHtml(loc) {
    var acoesHtml = "";
    if (loc.acoes && loc.acoes.length > 0) {
      var itens = loc.acoes
        .map(function (ag) {
          var badgeSobre = ag.em_sobreposicao
            ? '<span style="display:inline-block;margin-left:6px;padding:1px 6px;border-radius:6px;background:#fef3c7;color:#92400e;font-size:10px;font-weight:700;">+1 entidade no turno</span>'
            : "";
          return (
            '<li style="padding:7px 0;border-bottom:1px solid #f5f5f4;">' +
            '<div style="font-weight:700;color:#1c1917;font-size:12px;">' +
            escapeHtml(ag.entidade_nome) +
            badgeSobre +
            "</div>" +
            '<div style="color:#57534e;font-size:11px;margin-top:2px;">' +
            escapeHtml(ag.resumo_quando) +
            " · <strong>" +
            escapeHtml(ag.resumo_horario) +
            "</strong> (" +
            escapeHtml(ag.tipo_alimentacao_display) +
            ")</div>" +
            "</li>"
          );
        })
        .join("");

      acoesHtml =
        '<div style="margin-top:10px;">' +
        '<div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#78716c;letter-spacing:0.04em;">Atuação Cadastrada (' +
        loc.acoes.length +
        ")</div>" +
        '<ul style="list-style:none;padding:0;margin:4px 0 0 0;max-height:145px;overflow-y:auto;">' +
        itens +
        "</ul></div>";
    } else {
      acoesHtml =
        '<div style="margin-top:10px;padding:8px 10px;border-radius:10px;background:#fff1f2;color:#9f1239;font-size:12px;font-weight:600;">' +
        "Nenhuma entidade cadastrada neste ponto ainda. Região precisando de assistência!" +
        "</div>";
    }

    var lacunaHtml = loc.turnos_desassistidos
      ? '<div style="margin-top:8px;padding:6px 8px;border-radius:8px;background:#fff7ed;color:#9a3412;font-size:11px;">' +
        "<strong>Lacuna mapeada:</strong> " +
        escapeHtml(loc.turnos_desassistidos) +
        "</div>"
      : "";

    return (
      '<div style="padding:14px 16px;font-family:Plus Jakarta Sans,sans-serif;">' +
      '<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">' +
      '<span style="font-size:10px;font-weight:800;text-transform:uppercase;padding:3px 8px;border-radius:999px;color:#fff;background:' +
      loc.cor_hex +
      ';">' +
      escapeHtml(loc.status_rotulo) +
      "</span>" +
      '<span style="font-size:11px;color:#78716c;font-weight:600;">' +
      escapeHtml(loc.bairro) +
      "</span></div>" +
      '<h3 style="margin:8px 0 2px 0;font-size:15px;font-weight:800;color:#1c1917;">' +
      escapeHtml(loc.nome) +
      "</h3>" +
      '<p style="margin:0;font-size:12px;color:#57534e;">' +
      escapeHtml(loc.tipo_display) +
      " · Concentração: " +
      escapeHtml(loc.concentracao_display) +
      "</p>" +
      lacunaHtml +
      acoesHtml +
      '<div style="margin-top:12px;padding-top:8px;border-top:1px solid #e7e5e4;text-align:right;">' +
      '<a href="' +
      escapeHtml(loc.url_detalhe) +
      '" style="font-size:12px;font-weight:700;color:#b45309;text-decoration:none;">Ver matriz de turnos do local &rarr;</a>' +
      "</div></div>"
    );
  }

  window.inicializarMapaConexao = function (config) {
    var container = document.getElementById(config.elementId);
    if (!container || typeof L === "undefined") return null;

    var mapa = L.map(config.elementId, {
      scrollWheelZoom: config.scrollWheelZoom !== false,
    }).setView([config.centroLat, config.centroLng], config.zoom || 13);

    var tileUrl =
      (document.body && document.body.dataset && document.body.dataset.tileUrl) ||
      "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png";

    L.tileLayer(tileUrl, {
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; CARTO',
      subdomains: "abcd",
      maxZoom: 19,
    }).addTo(mapa);

    var camadaMarkers = L.layerGroup().addTo(mapa);
    var indiceMarkers = {};

    function renderizarLocais(listaLocais, ajustarZoom) {
      camadaMarkers.clearLayers();
      indiceMarkers = {};
      var bounds = [];

      (listaLocais || []).forEach(function (loc) {
        if (typeof loc.latitude !== "number" || typeof loc.longitude !== "number") {
          return;
        }
        var desassistido = loc.status_codigo === "DESASSISTIDO";
        var marker = L.marker([loc.latitude, loc.longitude], {
          icon: criarIconePin(loc.cor_hex || "#059669", desassistido),
        });
        marker.bindPopup(montarPopupHtml(loc), { maxWidth: 340 });
        marker.addTo(camadaMarkers);
        indiceMarkers[loc.id] = marker;
        bounds.push([loc.latitude, loc.longitude]);
      });

      if (ajustarZoom && bounds.length > 0) {
        if (bounds.length === 1) {
          mapa.setView(bounds[0], 15);
        } else {
          mapa.fitBounds(bounds, { padding: [40, 40], maxZoom: 15 });
        }
      }
    }

    renderizarLocais(config.locaisIniciais || [], false);

    window.focarLocalNoMapa = function (lat, lng, id) {
      mapa.flyTo([lat, lng], 16, { duration: 0.7 });
      var mk = indiceMarkers[id];
      if (mk) {
        setTimeout(function () {
          mk.openPopup();
        }, 450);
      }
    };

    return {
      mapa: mapa,
      renderizarLocais: renderizarLocais,
    };
  };
})();
