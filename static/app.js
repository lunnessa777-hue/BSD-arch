const $ = (id) => document.getElementById(id);
let selectedOdds = null;
function showStatus(message, error = false) {$("status").textContent = message || ""; $("status").className = "status" + (error ? " error" : "");}
function fmtDate(value) {if (!value) return "—"; const date = new Date(value); return Number.isNaN(date.getTime()) ? value : date.toLocaleString("tr-TR", {dateStyle:"medium", timeStyle:"short", timeZone:"UTC"}) + " UTC";}
async function getJSON(url) {const response = await fetch(url); const data = await response.json(); if (!response.ok) throw new Error(data.error || "İstek başarısız."); return data;}
function setOdds(odds) {selectedOdds = odds; $("odd-home").textContent = odds.home ?? "—"; $("odd-draw").textContent = odds.draw ?? "—"; $("odd-away").textContent = odds.away ?? "—"; $("search-history").disabled = [odds.home,odds.draw,odds.away].some(v => v === null || v === undefined);}
$("fixture-form").addEventListener("submit", async (event) => {event.preventDefault(); $("fixture-list").classList.add("hidden"); $("odds-panel").classList.add("hidden"); $("results-panel").classList.add("hidden"); showStatus("BSD üzerinde maçlar aranıyor…"); const home = $("home-team").value.trim(), away = $("away-team").value.trim(); try {const data = await getJSON("/api/fixtures?home="+encodeURIComponent(home)+"&away="+encodeURIComponent(away)); const list=$("fixture-list"); list.innerHTML=""; list.classList.remove("hidden"); if (!data.fixtures.length) {list.textContent="Bu ev sahibi / deplasman sırasıyla yaklaşan bir maç bulunamadı."; showStatus(""); return;} data.fixtures.forEach(fixture=>{const button=document.createElement("button"); button.className="fixture-option"; const left=document.createElement("span"), title=document.createElement("strong"), meta=document.createElement("small"), right=document.createElement("span"); title.textContent=fixture.home_team+" — "+fixture.away_team; meta.textContent=(fixture.league||"Lig bilgisi yok")+" · "+fmtDate(fixture.date); left.append(title,meta); right.textContent="#"+fixture.id+" →"; button.append(left,right); button.addEventListener("click",()=>chooseFixture(fixture)); list.append(button);}); showStatus(data.fixtures.length+" uygun maç bulundu. Karşılaştırılacak maçı seç.");} catch(error){showStatus(error.message,true);}});
async function chooseFixture(fixture) {showStatus("Seçilen maçın consensus oranları alınıyor…"); try {const data=await getJSON("/api/fixture/"+fixture.id+"/odds"); $("selected-fixture").textContent=fixture.home_team+" — "+fixture.away_team+" · "+(fixture.league||"Lig bilgisi yok")+" · "+fmtDate(fixture.date); setOdds(data.odds); $("odds-panel").classList.remove("hidden"); $("results-panel").classList.add("hidden"); showStatus("Oranlar alındı. Geçmiş arşivde birebir eşleşme arayabilirsin.");} catch(error){showStatus(error.message,true);}}
$("search-history").addEventListener("click",async()=>{if(!selectedOdds)return; showStatus("Arşiv indeksi taranıyor…"); $("results-panel").classList.add("hidden"); const params=new URLSearchParams({home:selectedOdds.home,draw:selectedOdds.draw,away:selectedOdds.away}); try {const data=await getJSON("/api/historical-matches?"+params); $("match-count").textContent=data.count.toLocaleString("tr-TR"); $("summary-odds").textContent=data.odds.home.toFixed(2)+" / "+data.odds.draw.toFixed(2)+" / "+data.odds.away.toFixed(2); const body=$("results-body"); body.innerHTML=""; $("empty-state").classList.toggle("hidden",data.count!==0); data.matches.forEach(match=>{const tr=document.createElement("tr"); const cells=[fmtDate(match.date),match.league||"—",match.home_team||"—",match.away_team||"—",match.odds.home.toFixed(2)+" / "+match.odds.draw.toFixed(2)+" / "+match.odds.away.toFixed(2),match.home_score===null||match.away_score===null?"—":match.home_score+" - "+match.away_score]; cells.forEach(value=>{const td=document.createElement("td"); td.textContent=value; tr.append(td);}); body.append(tr);}); const s=data.index_stats; $("coverage-note").textContent="İndeks: "+s.indexed.toLocaleString("tr-TR")+" maçta üç kapanış consensus 1X2 oranı mevcut. Kapanış oranı eksik kayıtlar exact aramaya alınmadı."; $("results-panel").classList.remove("hidden"); showStatus("Arama tamamlandı.");} catch(error){showStatus(error.message,true);}});

$("rebuild-index").addEventListener("click", async () => {
  const button = $("rebuild-index");
  button.disabled = true;
  button.textContent = "İNDEKS YENİLENİYOR…";
  showStatus("Arşiv dosyaları yeniden indeksleniyor…");
  try {
    const response = await fetch("/api/rebuild-index", {method:"POST"});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "İndeks yenilenemedi.");
    showStatus("İndeks yenilendi. " + data.index_stats.indexed.toLocaleString("tr-TR") + " maç indekslendi.");
  } catch (error) {
    showStatus(error.message, true);
  } finally {
    button.disabled = false;
    button.textContent = "ARŞİV İNDEKSİNİ YENİLE";
  }
});
