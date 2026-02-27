/**
 * CoopamelWallet — gestão de credenciais de mel em localStorage.
 *
 * Chave de armazenamento: 'coopamel_credentials' -> array de objetos credential (W3C VC)
 *
 * Adapted from C:\ws-ethereum\DID-WEB-ISTER\static\js\wallet.js
 * Changes:
 *   - STORAGE_KEY updated to 'coopamel_credentials'
 *   - renderWalletHome: detects HoneyOriginQualityCertificate type
 *   - loadClaimPage: detects credential type and delegates to displayHoneyCredential
 *   - loadViewPage: detects credential type and shows honey-specific fields
 */

const STORAGE_KEY = 'coopamel_credentials';

// ── Funciones de almacenamiento ──────────────────────────────────────────────

function getCredentials() {
    try {
        return JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]');
    } catch {
        return [];
    }
}

function saveCredential(credential) {
    const credentials = getCredentials();
    // Evitar duplicados por ID
    const exists = credentials.some(c => c.id === credential.id);
    if (!exists) {
        credentials.push(credential);
        localStorage.setItem(STORAGE_KEY, JSON.stringify(credentials));
    }
    return !exists;
}

function deleteCredential(credentialId) {
    const credentials = getCredentials().filter(c => c.id !== credentialId);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(credentials));
}

function getCredentialById(credentialId) {
    return getCredentials().find(c => c.id === credentialId) || null;
}

function isHoneyCredential(credential) {
    return (credential.type || []).includes('HoneyOriginQualityCertificate');
}

// ── Página: index.html ───────────────────────────────────────────────────────

function renderWalletHome() {
    const listEl = document.getElementById('credential-list');
    const emptyEl = document.getElementById('empty-state');
    if (!listEl) return;

    const allCredentials = getCredentials();

    // Filter out corrupted credentials (no ID or invalid structure)
    const validCredentials = allCredentials.filter(cred => {
        return cred && cred.id && typeof cred.id === 'string';
    });

    // If we filtered out corrupted credentials, clean up localStorage
    if (allCredentials.length !== validCredentials.length) {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(validCredentials));
        console.log(`Removed ${allCredentials.length - validCredentials.length} corrupted credential(s)`);
    }

    if (validCredentials.length === 0) {
        if (emptyEl) emptyEl.style.display = 'block';
        listEl.style.display = 'none';
        return;
    }

    if (emptyEl) emptyEl.style.display = 'none';
    listEl.style.display = 'block';
    listEl.innerHTML = '';

    validCredentials.forEach(cred => {
        const card = document.createElement('div');
        card.className = 'credential-card';

        if (isHoneyCredential(cred)) {
            card.innerHTML = buildHoneyCard(cred);
        } else {
            // Fallback for non-honey credentials (shouldn't happen in production)
            const subject = cred.credentialSubject || {};
            card.innerHTML = `
                <div class="credential-header">
                    <span class="credential-icon">📜</span>
                    <div>
                        <h3>Credencial</h3>
                        <p class="credential-meta">${subject.name || ''}</p>
                    </div>
                </div>
                <div class="credential-actions">
                    <button class="btn-delete" onclick="confirmDelete('${encodeURIComponent(cred.id)}')">Excluir</button>
                </div>
            `;
        }

        listEl.appendChild(card);
    });
}

function buildHoneyCard(cred) {
    /**
     * Build the HTML for a honey credential card in the wallet home.
     * Shows batch info, quality score, and certification badges.
     */
    const subject = cred.credentialSubject || {};
    const batch = subject.honeyBatch || {};
    const quality = subject.qualityAnalysis || {};
    const certs = subject.certifications || {};

    const scoreColor = quality.qualityScore >= 80 ? '#28a745' :
                       quality.qualityScore >= 60 ? '#ffc107' : '#dc3545';

    let badges = '';
    if (certs.organic && certs.organic.certified) {
        badges += '<span class="badge badge-organic">🌿 Orgânico</span> ';
    }
    if (certs.sustainable) {
        badges += '<span class="badge badge-sustainable">♻️ Sustentável</span>';
    }

    return `
        <div class="credential-header">
            <span class="credential-icon">🍯</span>
            <div>
                <h3>${batch.batchNumber || 'Lote de Mel'}</h3>
                <p class="credential-meta">${subject.name || ''}</p>
            </div>
        </div>
        <div class="credential-details">
            <span>📅 ${batch.harvestDate || ''}</span>
            <span>🌸 ${batch.floralType || ''}</span>
            <span>⚖️ ${batch.quantityKg ? batch.quantityKg + ' kg' : ''}</span>
            <span style="color:${scoreColor};font-weight:700">★ ${quality.qualityScore || '-'}/100</span>
        </div>
        ${badges ? `<div class="credential-badges">${badges}</div>` : ''}
        <div class="credential-actions">
            <button class="btn-view" onclick="viewCredential('${encodeURIComponent(cred.id)}')">Ver detalhes</button>
            <button class="btn-delete" onclick="confirmDelete('${encodeURIComponent(cred.id)}')">Excluir</button>
        </div>
    `;
}

function viewCredential(encodedId) {
    const id = decodeURIComponent(encodedId);
    window.location.href = `/wallet/view?id=${encodeURIComponent(id)}`;
}

function confirmDelete(encodedId) {
    if (confirm('Excluir esta credencial da sua wallet? Esta ação não pode ser desfeita.')) {
        deleteCredential(decodeURIComponent(encodedId));
        renderWalletHome();
    }
}

// ── Página: claim.html ───────────────────────────────────────────────────────

async function loadClaimPage(claimId) {
    const statusEl = document.getElementById('status');
    const contentEl = document.getElementById('credential-content');
    const saveBtn = document.getElementById('save-btn');

    if (!statusEl) return;

    try {
        statusEl.textContent = 'Carregando credencial...';

        const response = await fetch(`/api/credentials/${claimId}`);
        const result = await response.json();

        if (!response.ok) {
            statusEl.textContent = result.error || 'Credencial não encontrada.';
            return;
        }

        const credential = result.data;

        statusEl.style.display = 'none';
        contentEl.style.display = 'block';

        if (isHoneyCredential(credential)) {
            displayHoneyCredential(credential, contentEl);
        } else {
            // Fallback: ISTER-style display
            const subject = credential.credentialSubject || {};
            const course = subject.hasCredential || {};
            document.getElementById('c-name').textContent = subject.name || '-';
            document.getElementById('c-course').textContent = course.courseName || '-';
            document.getElementById('c-date').textContent = course.completionDate || '-';
            document.getElementById('c-grade').textContent = course.grade || '-';
            document.getElementById('c-issuer').textContent = credential.issuer || '-';
            document.getElementById('c-issued').textContent =
                new Date(credential.issuanceDate).toLocaleDateString('pt-BR');
        }

        // Mark as claimed (idempotent)
        fetch(`/api/credentials/${claimId}/claim`, { method: 'POST' });

        // Check if already saved
        if (getCredentialById(credential.id)) {
            saveBtn.textContent = '✓ Já salvo na sua wallet';
            saveBtn.disabled = true;
        }

        saveBtn.addEventListener('click', async () => {
            const saved = saveCredential(credential);
            if (saved) {
                saveBtn.textContent = '✓ Salvo na wallet';
                saveBtn.disabled = true;
                saveBtn.className = 'btn-saved';
            }
        });

    } catch (error) {
        statusEl.textContent = 'Erro ao carregar a credencial: ' + error.message;
    }
}

function displayHoneyCredential(credential, container) {
    /**
     * Render honey credential details on the claim page.
     * Shows batch info, quality analysis, certifications, and blockchain hash.
     */
    const subject = credential.credentialSubject || {};
    const batch = subject.honeyBatch || {};
    const quality = subject.qualityAnalysis || {};
    const certs = subject.certifications || {};

    const scoreColor = quality.qualityScore >= 80 ? '#28a745' :
                       quality.qualityScore >= 60 ? '#ffc107' : '#dc3545';

    container.innerHTML = `
        <div class="issuer-badge" id="c-issuer">${credential.issuer || ''}</div>

        <div class="detail-row">
            <span class="detail-label">Apicultor</span>
            <span class="detail-value">${subject.name || '-'}</span>
        </div>
        <div class="detail-row">
            <span class="detail-label">Lote</span>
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
            <span class="detail-label">Tipo Floral</span>
            <span class="detail-value">${batch.floralType || '-'}</span>
        </div>
        <div class="detail-row">
            <span class="detail-label">Quantidade</span>
            <span class="detail-value">${batch.quantityKg ? batch.quantityKg + ' kg' : '-'}</span>
        </div>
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
            <span class="detail-value" style="color:${scoreColor};font-weight:700">${quality.qualityScore || '-'}/100</span>
        </div>
        ${certs.organic && certs.organic.certified ? `
        <div class="detail-row">
            <span class="detail-label">Orgânico</span>
            <span class="detail-value">✓ ${certs.organic.standard || 'Certificado'}</span>
        </div>` : ''}
        ${certs.sustainable ? `
        <div class="detail-row">
            <span class="detail-label">Sustentável</span>
            <span class="detail-value">✓ Produção Sustentável</span>
        </div>` : ''}
        <div class="detail-row">
            <span class="detail-label">Hash Blockchain</span>
            <span class="detail-value" style="font-family:monospace;font-size:0.85em">${(subject.blockchainHash || '').substring(0, 16)}... <span style="color:#999">(Simulado)</span></span>
        </div>
        <div class="detail-row">
            <span class="detail-label">DID Apicultor</span>
            <span class="detail-value" style="font-size:0.82em;word-break:break-all">${subject.id || '-'}</span>
        </div>
        <div class="detail-row">
            <span class="detail-label">Emitido em</span>
            <span class="detail-value">${new Date(credential.issuanceDate).toLocaleDateString('pt-BR')}</span>
        </div>
        ${subject.evidence && (subject.evidence.processPhotos?.length || subject.evidence.labDocument) ? `
        <div style="margin-top:20px;padding-top:20px;border-top:1px solid #f0f0f0">
            <h4 style="font-size:0.9em;color:#333;margin-bottom:12px">📸 Evidências</h4>
            ${subject.evidence.processPhotos?.length ? `
            <div style="margin-bottom:12px">
                <span style="font-size:0.85em;color:#888;display:block;margin-bottom:8px">Fotos do Processo:</span>
                <div style="display:flex;gap:8px;flex-wrap:wrap">
                    ${subject.evidence.processPhotos.map((url, i) =>
                        `<a href="${url}" target="_blank" style="display:block;width:80px;height:80px;border-radius:8px;overflow:hidden;border:2px solid #e0e0e0">
                            <img src="${url}" alt="Foto ${i+1}" style="width:100%;height:100%;object-fit:cover">
                        </a>`
                    ).join('')}
                </div>
            </div>` : ''}
            ${subject.evidence.labDocument ? `
            <div>
                <span style="font-size:0.85em;color:#888;display:block;margin-bottom:8px">Documento de Análise:</span>
                <a href="${subject.evidence.labDocument}" target="_blank" style="display:inline-block;padding:8px 12px;background:#f0f0f0;border-radius:6px;text-decoration:none;color:#333;font-size:0.85em">
                    📄 Ver documento
                </a>
            </div>` : ''}
        </div>` : ''}
    `;
}

// ── Página: view_credential.html ─────────────────────────────────────────────

function loadViewPage() {
    const params = new URLSearchParams(window.location.search);
    const credentialId = params.get('id');

    if (!credentialId) {
        window.location.href = '/wallet/';
        return;
    }

    const credential = getCredentialById(credentialId);

    if (!credential) {
        window.location.href = '/wallet/';
        return;
    }

    if (isHoneyCredential(credential)) {
        loadHoneyViewPage(credential);
    } else {
        // ISTER-style fallback
        const subject = credential.credentialSubject || {};
        const course = subject.hasCredential || {};
        document.getElementById('v-name').textContent = subject.name || '-';
        document.getElementById('v-student-id').textContent = subject.studentId || '-';
        document.getElementById('v-course').textContent = course.courseName || '-';
        document.getElementById('v-date').textContent = course.completionDate || '-';
        document.getElementById('v-grade').textContent = course.grade || '-';
        document.getElementById('v-issuer').textContent = credential.issuer || '-';
        document.getElementById('v-issued').textContent =
            new Date(credential.issuanceDate).toLocaleDateString('pt-BR');
        document.getElementById('v-id').textContent = credential.id || '-';
    }

    // Show full JSON
    const jsonEl = document.getElementById('v-json');
    if (jsonEl) {
        jsonEl.textContent = JSON.stringify(credential, null, 2);
    }

    // Copy JSON button
    const copyBtn = document.getElementById('copy-btn');
    if (copyBtn) {
        copyBtn.addEventListener('click', () => {
            navigator.clipboard.writeText(JSON.stringify(credential, null, 2));
            copyBtn.textContent = '✓ Copiado';
            setTimeout(() => { copyBtn.textContent = 'Copiar JSON'; }, 2000);
        });
    }
}

function loadHoneyViewPage(credential) {
    /**
     * Populate view_credential.html with honey credential data.
     * Maps honey fields to the generic template element IDs.
     */
    const subject = credential.credentialSubject || {};
    const batch = subject.honeyBatch || {};
    const quality = subject.qualityAnalysis || {};
    const nameEl = document.getElementById('v-name');
    if (nameEl) nameEl.textContent = subject.name || '-';

    const courseEl = document.getElementById('v-course');
    if (courseEl) courseEl.textContent = batch.batchNumber || 'Lote de Mel';

    const gradeEl = document.getElementById('v-grade');
    if (gradeEl) gradeEl.textContent = quality.qualityScore ? quality.qualityScore + '/100' : '-';

    const name2El = document.getElementById('v-name-2');
    if (name2El) name2El.textContent = subject.name || '-';

    const studentIdEl = document.getElementById('v-student-id');
    if (studentIdEl) studentIdEl.textContent = (subject.id || '-').substring(0, 50) + '...';

    const dateEl = document.getElementById('v-date');
    if (dateEl) dateEl.textContent = batch.harvestDate || '-';

    const issuerEl = document.getElementById('v-issuer');
    if (issuerEl) issuerEl.textContent = credential.issuer || '-';

    const issuedEl = document.getElementById('v-issued');
    if (issuedEl) issuedEl.textContent = credential.issuanceDate
        ? new Date(credential.issuanceDate).toLocaleDateString('pt-BR') : '-';

    const idEl = document.getElementById('v-id');
    if (idEl) idEl.textContent = credential.id || '-';

    // Display evidence if available
    if (subject.evidence && (subject.evidence.processPhotos?.length || subject.evidence.labDocument)) {
        const evidenceSection = document.getElementById('evidence-section');
        const evidenceContent = document.getElementById('evidence-content');

        if (evidenceSection && evidenceContent) {
            let html = '';

            if (subject.evidence.processPhotos?.length) {
                html += `
                    <div style="margin-bottom:16px">
                        <div class="detail-label" style="margin-bottom:8px">Fotos do Processo:</div>
                        <div style="display:flex;gap:10px;flex-wrap:wrap">
                            ${subject.evidence.processPhotos.map((url, i) =>
                                `<a href="${url}" target="_blank" style="display:block;width:100px;height:100px;border-radius:8px;overflow:hidden;border:2px solid #e0e0e0">
                                    <img src="${url}" alt="Foto ${i+1}" style="width:100%;height:100%;object-fit:cover">
                                </a>`
                            ).join('')}
                        </div>
                    </div>
                `;
            }

            if (subject.evidence.labDocument) {
                html += `
                    <div class="detail-row">
                        <span class="detail-label">Documento de Análise</span>
                        <span class="detail-value">
                            <a href="${subject.evidence.labDocument}" target="_blank" style="color:#0E4E0B;text-decoration:none;font-weight:600">
                                📄 Ver documento →
                            </a>
                        </span>
                    </div>
                `;
            }

            evidenceContent.innerHTML = html;
            evidenceSection.style.display = 'block';
        }
    }
}

// ── Página: recover.html ─────────────────────────────────────────────────────

async function recoverCredentials() {
    const emailEl = document.getElementById('email');
    const statusEl = document.getElementById('recover-status');
    const email = emailEl ? emailEl.value.trim() : '';

    if (statusEl) statusEl.style.display = 'block';

    if (!email) {
        if (statusEl) statusEl.textContent = 'Insira seu e-mail.';
        return;
    }

    if (statusEl) statusEl.textContent = 'Buscando credenciais...';

    try {
        const response = await fetch('/api/recover', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email })
        });
        const result = await response.json();
        const credentials = result.data?.credentials || [];

        if (credentials.length === 0) {
            if (statusEl) statusEl.textContent = 'Nenhuma credencial encontrada para esse e-mail.';
            return;
        }

        let saved = 0;
        for (const cred of credentials) {
            if (saveCredential(cred)) {
                saved++;
                // Extract claim_id from credential ID: did:web:.../credentials/CLAIM_ID
                const parts = (cred.id || '').split('/credentials/');
                if (parts.length === 2) {
                    await fetch(`/api/credentials/${parts[1]}/claim`, { method: 'POST' });
                }
            }
        }

        if (statusEl) {
            statusEl.textContent = saved > 0
                ? `✓ ${saved} credencial(is) recuperada(s) e salva(s) na sua wallet.`
                : 'As credenciais já estavam na sua wallet.';
        }
    } catch (error) {
        if (statusEl) statusEl.textContent = 'Erro: ' + error.message;
    }
}
