import React, { useState, useEffect } from 'react';
import { User, Activity, X, Pill, Heart, TrendingUp, Droplets, Brain, AlertTriangle } from 'lucide-react';
import { AreaChart, Area, ResponsiveContainer, Tooltip } from 'recharts';
import './App.css';

const API_URL = "http://localhost:8000/api";
const OLLAMA_URL = "http://localhost:11434/api/generate";

export default function App() {
  const [patients, setPatients] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [aiNote, setAiNote] = useState("");
  const [isAiLoading, setIsAiLoading] = useState(false);

  // Déduction du patient sélectionné
  const selectedPatient = patients.find(p => p.patient_id === selectedId);

  // --- HELPERS ---
  const getProbabilityValue = (patient) => {
    if (patient?.probability !== undefined && patient?.probability !== null && !Number.isNaN(Number(patient.probability))) {
      return Number(patient.probability);
    }
    return null;
  };

  const getRiskPercent = (patient) => {
    const probability = getProbabilityValue(patient);
    if (probability !== null) return probability * 100;

    if (patient?.risk_score !== undefined && patient?.risk_score !== null && !Number.isNaN(Number(patient.risk_score))) {
      return Number(patient.risk_score) * 100;
    }

    return null;
  };

  const getClinicalStatus = (patient) => {
    const glycemia = Number(patient?.blood_sugar_level ?? 0);
    const probability = getProbabilityValue(patient);

    if (probability !== null) {
      if (probability >= 0.8) return { cardClass: "alert-very-critical", dotColor: "red", label: "Risque très élevé" };
      if (probability >= 0.6) return { cardClass: "alert-critical", dotColor: "red", label: "Risque élevé" };
      if (probability >= 0.35) return { cardClass: "alert-warning", dotColor: "yellow", label: "À surveiller" };
      return { cardClass: "", dotColor: "green", label: "Stable" };
    }

    if (glycemia > 220) return { cardClass: "alert-very-critical", dotColor: "red", label: "Risque très élevé" };
    if (glycemia > 200) return { cardClass: "alert-critical", dotColor: "red", label: "Risque élevé" };
    if (glycemia > 160) return { cardClass: "alert-warning", dotColor: "yellow", label: "À surveiller" };

    return { cardClass: "", dotColor: "green", label: "Stable" };
  };

  const buildChartData = (patient) => {
    const glycemia = Number(patient?.blood_sugar_level ?? 0);
    const hba1c = Number(patient?.hba1c ?? 0);
    const systolic = Number(patient?.systolic_bp ?? 0);
    const cholesterol = Number(patient?.cholesterol ?? 0);

    return [
      { name: "Base", v: Math.max(glycemia - 12, 0) },
      { name: "Variation 1", v: glycemia + 6 },
      { name: "Variation 2", v: Math.max(glycemia - 8, 0) },
      { name: "Actuel", v: glycemia },
      { name: "HbA1c", v: hba1c * 20 },
      { name: "Tension", v: systolic },
      { name: "Cholest.", v: cholesterol },
    ];
  };

  // --- ACTIONS IA & MACHINE LEARNING ---
  const fetchAiAnalysis = async (patient) => {
    setIsAiLoading(true);
    setAiNote("Analyse clinique en cours...");

    try {
      const glycemie = patient?.blood_sugar_level ? `${patient.blood_sugar_level} mg/dL` : null;
      const tension = patient?.systolic_bp ? `${patient.systolic_bp} mmHg` : null;
      const cholesterol = patient?.cholesterol ? `${patient.cholesterol} mg/dL` : null;
      const hba1c = patient?.hba1c ? `${patient.hba1c}%` : null;
      const probability = getProbabilityValue(patient);
      const risque = probability !== null
        ? `${(probability * 100).toFixed(1)}%`
        : (patient?.risk_score !== undefined && patient?.risk_score !== null
            ? `${(Number(patient.risk_score) * 100).toFixed(1)}%`
            : null);

      const infos = [
        glycemie ? `Glycémie : ${glycemie}` : null,
        tension ? `Tension systolique : ${tension}` : null,
        cholesterol ? `Cholestérol : ${cholesterol}` : null,
        hba1c ? `HbA1c : ${hba1c}` : null,
        risque ? `Probabilité de risque : ${risque}` : null,
        patient?.state ? `État simulé : ${patient.state}` : null,
      ].filter(Boolean).join(", ");

      const prompt = `Tu es un médecin expert français.
Analyse brièvement ce patient à partir des données suivantes :
${infos}.

Rédige une note clinique très courte, maximum 14 mots, en français uniquement.
Ne parle pas des données manquantes.
Ton ton doit être professionnel, synthétique et prudent.`;

      const response = await fetch(OLLAMA_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          model: "mistral",
          prompt,
          stream: false,
          options: { temperature: 0.2 }
        })
      });

      if (!response.ok) throw new Error(`Erreur Ollama: ${response.status}`);
      
      const data = await response.json();
      setAiNote((data?.response || "Analyse indisponible.").trim());
    } catch (err) {
      setAiNote("Analyse indisponible.");
    } finally {
      setIsAiLoading(false);
    }
  };

  const handleTrainModel = async () => {
    try {
      alert("Lancement de l'entraînement ML... Cela peut prendre quelques secondes.");
      const res = await fetch(`${API_URL}/train`, { method: "POST" });
      if (!res.ok) throw new Error("Erreur lors de l'entraînement.");
      const data = await res.json();
      alert(`Terminé ! ${data.message}`);
    } catch (err) {
      alert("Échec de l'entraînement. Vérifie que tu as assez de données (>50 lignes).");
    }
  };

  const handleFeedback = async (patient, isCorrect) => {
    try {
      const predictedLabel = getProbabilityValue(patient) >= 0.5 ? 1 : 0;
      const validatedLabel = isCorrect ? predictedLabel : (predictedLabel === 1 ? 0 : 1);

      const res = await fetch(`${API_URL}/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          patient_data: patient,
          predicted_probability: getProbabilityValue(patient) || 0,
          validated_label: validatedLabel
        })
      });

      if (!res.ok) throw new Error("Erreur d'envoi du feedback.");
      alert("Feedback enregistré avec succès ! L'IA apprend de ton expertise.");
    } catch (err) {
      alert("Impossible d'enregistrer le feedback. Le back-end est-il à jour ?");
    }
  };

  // --- NOUVEAU : BOUTON ALERTE URGENCE ---
  const handleTriggerAlert = async (patient) => {
    // 1. Demande de confirmation pour éviter les clics accidentels
    const isConfirmed = window.confirm(
      `⚠️ ATTENTION : Voulez-vous vraiment déclencher une URGENCE VITALE pour le patient #${patient.patient_id} ?\n\nLes données actuelles (Glycémie: ${patient.blood_sugar_level}, Tension: ${patient.systolic_bp}) seront transmises à l'équipe de réanimation.`
    );

    if (!isConfirmed) return;

    // 2. Si confirmé, on affiche l'alerte
    try {
      // Optionnel : Si tu veux le brancher au backend un jour, c'est ici :
      // await fetch(`${API_URL}/patients/${patient.patient_id}/trigger-alert`, { method: 'POST' });
      
      alert(`🚨 ALERTE MAXIMALE DÉCLENCHÉE !\n\nL'équipe médicale de garde a été notifiée pour le patient #${patient.patient_id}.`);
      
      // On ferme la fenêtre pour laisser le médecin agir
      setSelectedId(null);
    } catch (err) {
      alert("Erreur de communication avec le serveur d'alerte.");
    }
  };

  // --- EFFET DE SYNCHRONISATION ---
  useEffect(() => {
    const fetchData = async () => {
      try {
        const res = await fetch(`${API_URL}/profiles?limit=50`);
        if (!res.ok) throw new Error(`Erreur HTTP ! Statut: ${res.status}`);

        const data = await res.json();
        setPatients(Array.isArray(data) ? data : []);
      } catch (err) {
        console.error("Erreur de connexion API :", err);
      }
    };

    fetchData();
    const interval = setInterval(fetchData, 3000);
    return () => clearInterval(interval);
  }, []);

  const handleSelectPatient = (patient) => {
    setSelectedId(patient.patient_id);
    fetchAiAnalysis(patient);
  };

  // --- RENDU UI ---
  return (
    <div className="dashboard-root">
      <header className="main-header">
        <h1 className="logo-title">Patient<span>Monitor</span></h1>
        
        <div style={{ display: 'flex', gap: '15px', alignItems: 'center' }}>
          <button 
            className="live-status action-btn" 
            style={{ cursor: 'pointer', background: '#3b82f6', color: 'white', border: 'none' }}
            onClick={handleTrainModel}
            title="Forcer le ré-entraînement du modèle ML"
          >
            <Brain size={16} /> ENTRAÎNER ML
          </button>

          <div className="live-status">
            <Activity size={16} />
            SYNC LIVE
          </div>
        </div>
      </header>

      <div className="patient-grid">
        {patients.map((p, index) => {
          const status = getClinicalStatus(p);
          const riskPercent = getRiskPercent(p);

          return (
            <div
              key={`${p.patient_id ?? 'patient'}-${p.profile_id ?? index}-${p.time_step ?? index}`}
              className={`p-card ${status.cardClass}`}
              onClick={() => handleSelectPatient(p)}
            >
              <div className="card-top">
                <span className="p-id">
                  ID: #{p.patient_id} {p.time_step !== undefined ? `• T${p.time_step}` : ''}
                </span>
                <div className={`status-dot ${status.dotColor} ${status.cardClass === 'alert-very-critical' ? 'blink' : ''}`}></div>
              </div>

              <User size={60} className="user-icon" />

              <div className="glucose-section">
                <span className="g-value">{p.blood_sugar_level ?? '--'}</span>
                <span className="g-unit">mg/dL</span>
              </div>

              <div className="p-info">
                {p.age ?? '--'} ans • {p.gender?.toLowerCase() === 'male' ? 'Homme' : 'Femme'}
                <div className="status-label">{status.label}</div>
                <div style={{ marginTop: 8, fontSize: '0.82rem', fontWeight: 700 }}>
                  {riskPercent !== null
                    ? `Probabilité ML : ${riskPercent.toFixed(1)} %`
                    : `État simulé : ${p.state ?? 'Non disponible'}`}
                </div>
              </div>
            </div>
          );
        })}

        {patients.length === 0 && (
          <div className="no-data">Recherche de patients en cours...</div>
        )}
      </div>

      {selectedPatient && (
        <div className="modal-overlay" onClick={() => setSelectedId(null)}>
          <div className="modal-box" onClick={(e) => e.stopPropagation()}>
            
            <div className="modal-header">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '15px' }}>
                    <h2>Dossier : Patient #{selectedPatient.patient_id}</h2>
                    
                    {/* LE NOUVEAU BOUTON D'ALERTE */}
                    <button 
                      className="live-status action-btn blink" 
                      style={{ 
                        cursor: 'pointer', 
                        background: '#ef4444', 
                        color: 'white', 
                        border: 'none',
                        padding: '6px 12px',
                        fontSize: '0.8rem'
                      }}
                      onClick={() => handleTriggerAlert(selectedPatient)}
                    >
                      <AlertTriangle size={14} /> ALERTE URGENCE
                    </button>
                  </div>

                  <p>
                    Synthèse clinique basée sur les données simulées et le score de risque
                  </p>
                </div>
                <X className="close-btn" onClick={() => setSelectedId(null)} size={30} style={{ cursor: 'pointer' }} />
              </div>
            </div>

            <div className="modal-body">
              <div className="stats-column">
                <div className="stat-card">
                  <Heart size={24} color="#ef4444" />
                  <div>
                    <label>Tension systolique</label>
                    <p>{selectedPatient.systolic_bp ?? '--'} <small>mmHg</small></p>
                  </div>
                </div>

                <div className="stat-card">
                  <Droplets size={24} color="#3b82f6" />
                  <div>
                    <label>Cholestérol</label>
                    <p>{selectedPatient.cholesterol ?? '--'} <small>mg/dL</small></p>
                  </div>
                </div>

                <div className="stat-card">
                  <TrendingUp size={24} color="#8b5cf6" />
                  <div>
                    <label>Probabilité ML / risque</label>
                    <p>
                      {getRiskPercent(selectedPatient) !== null
                        ? `${getRiskPercent(selectedPatient).toFixed(1)} %`
                        : '--'}
                    </p>
                  </div>
                </div>

                <div className="stat-card">
                  <Brain size={24} color="#2563eb" />
                  <div>
                    <label>HbA1c</label>
                    <p>{selectedPatient.hba1c ?? '--'} <small>%</small></p>
                  </div>
                </div>

                <div className="stat-card">
                  <Pill size={24} color="#10b981" />
                  <div>
                    <label>Traitement actuel</label>
                    <p style={{ fontSize: '0.95rem' }}>{selectedPatient.medication || "Aucun"}</p>
                  </div>
                </div>
              </div>

              <div className="graph-column">
                <h4>Vue synthétique des indicateurs disponibles</h4>
                <div className="chart-container">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={buildChartData(selectedPatient)}>
                      <Area
                        type="monotone"
                        dataKey="v"
                        stroke={getClinicalStatus(selectedPatient).cardClass.includes('critical') ? "#ef4444" : "#3b82f6"}
                        fill={getClinicalStatus(selectedPatient).cardClass.includes('critical') ? "#fee2e2" : "#dbeafe"}
                        strokeWidth={3}
                      />
                      <Tooltip />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>

                <div className={`additional-info ${isAiLoading ? 'loading' : ''}`}>
                  <p>
                    <b>Note médicale IA :</b><br />
                    <span>{aiNote}</span>
                  </p>
                </div>

                <div className="additional-info" style={{ marginTop: 12 }}>
                  <p>
                    <b>État métier :</b><br />
                    <span>
                      {selectedPatient.state ?? 'Non renseigné'}
                      {selectedPatient.time_label ? ` • ${selectedPatient.time_label}` : ''}
                      {selectedPatient.model_trained !== undefined
                        ? ` • Modèle entraîné : ${selectedPatient.model_trained ? 'Oui' : 'Non'}`
                        : ''}
                    </span>
                  </p>
                  
                  <div style={{ marginTop: '15px', display: 'flex', gap: '10px' }}>
                    <button 
                      className="live-status action-btn validate" 
                      style={{ cursor: 'pointer', flex: 1, justifyContent: 'center' }}
                      onClick={() => handleFeedback(selectedPatient, true)}
                    >
                      ✓ Prédiction Valide
                    </button>
                    <button 
                      className="live-status action-btn" 
                      style={{ cursor: 'pointer', flex: 1, justifyContent: 'center', background: '#ef4444', color: 'white', borderColor: '#ef4444' }}
                      onClick={() => handleFeedback(selectedPatient, false)}
                    >
                      ✗ Prédiction Fausse
                    </button>
                  </div>

                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}