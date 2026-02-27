/**
 * Verifier — client-side credential verification logic.
 *
 * Changes:
 *   - displayResults: detects HoneyOriginQualityCertificate and delegates to displayHoneyResults
 *   - Added: displayHoneyResults() — shows honey-specific fields
 */

async function runVerification() {
    const input = document.getElementById('credentialInput').value.trim();
    const resultsEl = document.getElementById('results');

    if (!input) {
        showError('Por favor, cole o JSON da credencial antes de verificar.');
        return;
    }

    let credential;
    try {
        credential = JSON.parse(input);
    } catch (e) {
        showError('JSON inválido: ' + e.message);
        return;
    }

    resultsEl.style.display = 'block';
    resultsEl.innerHTML = '<p style="text-align:center;color:#f59e0b;padding:24px;">Verificando...</p>';

    try {
        const response = await fetch('/verify/check', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ credential })
        });

        const result = await response.json();

        if (!response.ok || result.error) {
            showError(result.error || 'Erro na verificação.');
            return;
        }

        displayResults(result);

    } catch (error) {
        showError('Erro de conexão: ' + error.message);
    }
}

function displayResults(result) {
    const cred = result.credential || {};
    const types = cred.type || [];

    if (types.includes('HoneyOriginQualityCertificate')) {
        displayHoneyResults(result);
    } else {
        displayGenericResults(result);
    }
}

function displayHoneyResults(result) {
    /**
     * Display honey credential verification results.
     * Shows beekeeper info, batch details, quality analysis, and certifications.
     */
    const resultsEl = document.getElementById('results');
    const statusClass = result.valid ? 'valid' : 'invalid';
    const statusIcon = result.valid ? '✓' : '✗';
    const cred = result.credential || {};
    const subject = cred.credentialSubject || {};
    const batch = subject.honeyBatch || {};
    const quality = subject.qualityAnalysis || {};
    const certs = subject.certifications || {};

    const issuanceDateFormatted = cred.issuanceDate
        ? new Date(cred.issuanceDate).toLocaleDateString('pt-BR', { year: 'numeric', month: 'long', day: 'numeric' })
        : '-';

    const scoreColor = quality.qualityScore >= 80 ? '#28a745' :
                       quality.qualityScore >= 60 ? '#ffc107' : '#dc3545';

    resultsEl.innerHTML = `
        <div class="status-banner ${statusClass}">
            <h2>${statusIcon} ${result.message}</h2>
            <p>${result.valid
                ? 'Assinatura digital válida. Este certificado foi emitido pela Coopamel.'
                : 'Assinatura digital inválida. Este certificado pode ter sido alterado.'
            }</p>
        </div>

        <div class="detail-card">
            <h3>Informações do Apicultor</h3>
            <div class="detail-row">
                <span class="detail-label">Nome</span>
                <span class="detail-value">${subject.name || '-'}</span>
            </div>
            <div class="detail-row">
                <span class="detail-label">DID</span>
                <span class="detail-value">${subject.id || '-'}</span>
            </div>
            <div class="detail-row">
                <span class="detail-label">E-mail</span>
                <span class="detail-value">${subject.email || '-'}</span>
            </div>
        </div>

        <div class="detail-card">
            <h3>Lote de Mel</h3>
            <div class="detail-row">
                <span class="detail-label">Número do Lote</span>
                <span class="detail-value">${batch.batchNumber || '-'}</span>
            </div>
            <div class="detail-row">
                <span class="detail-label">Data da Colheita</span>
                <span class="detail-value">${batch.harvestDate || '-'}</span>
            </div>
            <div class="detail-row">
                <span class="detail-label">Localização</span>
                <span class="detail-value">${batch.location || '-'}</span>
            </div>
            <div class="detail-row">
                <span class="detail-label">Coordenadas</span>
                <span class="detail-value">${batch.coordinates ? batch.coordinates.latitude + ', ' + batch.coordinates.longitude : '-'}</span>
            </div>
            <div class="detail-row">
                <span class="detail-label">Tipo Floral</span>
                <span class="detail-value">${batch.floralType || '-'}</span>
            </div>
            <div class="detail-row">
                <span class="detail-label">Quantidade</span>
                <span class="detail-value">${batch.quantityKg ? batch.quantityKg + ' kg' : '-'}</span>
            </div>
        </div>

        <div class="detail-card">
            <h3>🔬 Análise de Qualidade</h3>
            <div class="detail-row">
                <span class="detail-label">Umidade</span>
                <span class="detail-value">${quality.moisture ? quality.moisture + '%' : '-'}</span>
            </div>
            <div class="detail-row">
                <span class="detail-label">HMF</span>
                <span class="detail-value">${quality.hmf ? quality.hmf + ' mg/kg' : '-'}</span>
            </div>
            <div class="detail-row">
                <span class="detail-label">Score de Qualidade</span>
                <span class="detail-value" style="color:${scoreColor};font-weight:700;font-size:1.2em">${quality.qualityScore || '-'}/100</span>
            </div>
            <div class="detail-row">
                <span class="detail-label">Hash Blockchain</span>
                <span class="detail-value" style="font-family:monospace;font-size:0.85em">
                    ${(subject.blockchainHash || '').substring(0, 20)}... <span style="color:#f59e0b">(Simulado)</span>
                </span>
            </div>
        </div>

        <div class="detail-card">
            <h3>Certificações</h3>
            <div class="detail-row">
                <span class="detail-label">Orgânico</span>
                <span class="detail-value">${certs.organic && certs.organic.certified
                    ? '✓ ' + (certs.organic.standard || 'Certificado')
                    : 'Não certificado'}</span>
            </div>
            <div class="detail-row">
                <span class="detail-label">Sustentável</span>
                <span class="detail-value">${certs.sustainable ? '✓ Certificado' : 'Não certificado'}</span>
            </div>
        </div>

        ${subject.evidence && (subject.evidence.processPhotos?.length || subject.evidence.labDocument) ? `
        <div class="detail-card">
            <h3>📸 Evidências</h3>
            ${subject.evidence.processPhotos?.length ? `
            <div style="margin-bottom:16px">
                <div class="detail-label" style="margin-bottom:8px">Fotos do Processo:</div>
                <div style="display:flex;gap:10px;flex-wrap:wrap">
                    ${subject.evidence.processPhotos.map((url, i) =>
                        `<a href="${url}" target="_blank" style="display:block;width:100px;height:100px;border-radius:8px;overflow:hidden;border:2px solid #e0e0e0">
                            <img src="${url}" alt="Foto ${i+1}" style="width:100%;height:100%;object-fit:cover">
                        </a>`
                    ).join('')}
                </div>
            </div>` : ''}
            ${subject.evidence.labDocument ? `
            <div class="detail-row">
                <span class="detail-label">Documento de Análise</span>
                <span class="detail-value">
                    <a href="${subject.evidence.labDocument}" target="_blank" style="color:#0E4E0B;text-decoration:none;font-weight:600">
                        📄 Ver documento →
                    </a>
                </span>
            </div>` : ''}
        </div>` : ''}

        <div class="detail-card">
            <h3>Informações da Credencial</h3>
            <div class="detail-row">
                <span class="detail-label">Emissor</span>
                <span class="detail-value">${cred.issuer || '-'}</span>
            </div>
            <div class="detail-row">
                <span class="detail-label">Data de Emissão</span>
                <span class="detail-value">${issuanceDateFormatted}</span>
            </div>
            <div class="detail-row">
                <span class="detail-label">ID da Credencial</span>
                <span class="detail-value">${cred.id || '-'}</span>
            </div>
        </div>

        <div class="result-actions">
            <button class="btn-secondary" onclick="resetVerifier()">Verificar outra credencial</button>
        </div>
    `;
}

function displayGenericResults(result) {
    /**
     * Fallback display for non-honey credentials.
     * Adapted from ISTER displayResults().
     */
    const resultsEl = document.getElementById('results');
    const statusClass = result.valid ? 'valid' : 'invalid';
    const statusIcon = result.valid ? '✓' : '✗';
    const cred = result.credential || {};
    const subject = cred.credentialSubject || {};
    const hasCred = subject.hasCredential || {};

    const issuanceDateFormatted = cred.issuanceDate
        ? new Date(cred.issuanceDate).toLocaleDateString('pt-BR', { year: 'numeric', month: 'long', day: 'numeric' })
        : '-';

    resultsEl.innerHTML = `
        <div class="status-banner ${statusClass}">
            <h2>${statusIcon} ${result.message}</h2>
        </div>
        <div class="detail-card">
            <h3>Informações</h3>
            <div class="detail-row">
                <span class="detail-label">Nome</span>
                <span class="detail-value">${subject.name || '-'}</span>
            </div>
            <div class="detail-row">
                <span class="detail-label">Emissor</span>
                <span class="detail-value">${cred.issuer || '-'}</span>
            </div>
            <div class="detail-row">
                <span class="detail-label">Data de Emissão</span>
                <span class="detail-value">${issuanceDateFormatted}</span>
            </div>
        </div>
        <div class="result-actions">
            <button class="btn-secondary" onclick="resetVerifier()">Verificar outra credencial</button>
        </div>
    `;
}

function showError(message) {
    const resultsEl = document.getElementById('results');
    resultsEl.style.display = 'block';
    resultsEl.innerHTML = `
        <div class="status-banner error">
            <h2>⚠ Erro</h2>
            <p>${message}</p>
        </div>
        <div class="result-actions">
            <button class="btn-secondary" onclick="resetVerifier()">Tentar novamente</button>
        </div>
    `;
}

function resetVerifier() {
    document.getElementById('credentialInput').value = '';
    document.getElementById('results').style.display = 'none';
    document.getElementById('results').innerHTML = '';
}

async function verifyByClaim(claimId) {
    const resultsEl = document.getElementById('results');
    resultsEl.style.display = 'block';
    resultsEl.innerHTML = '<p style="text-align:center;color:#f59e0b;padding:24px;">Carregando credencial...</p>';
    try {
        const res = await fetch(`/api/credentials/${claimId}`);
        const data = await res.json();
        if (!data.success) { showError(data.error || 'Credencial não encontrada.'); return; }
        document.getElementById('credentialInput').value = JSON.stringify(data.data, null, 2);
        runVerification();
    } catch (e) {
        showError('Erro ao carregar a credencial: ' + e.message);
    }
}
