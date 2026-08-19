import React, { useState, useEffect } from 'react';
import { reportLeak } from '../api/leaks';
import { API_BASE_URL } from '../api/client';

export default function ReportLeak({ onCreated }: { onCreated?: (id:number)=>void }) {
  const [buildings, setBuildings] = useState<Array<{id:number,name:string}>>([]);
  const [zones, setZones] = useState<Array<{id:number,name:string}>>([]);
  const [buildingId, setBuildingId] = useState<number | null>(null);
  const [zoneId, setZoneId] = useState<number | null>(null);
  const [severity, setSeverity] = useState<number>(3);
  const [leakType, setLeakType] = useState<string>('');
  const [description, setDescription] = useState<string>('');
  const [photo, setPhoto] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [buildingLoading, setBuildingLoading] = useState(false);
  const [zoneLoading, setZoneLoading] = useState(false);
  const [buildingError, setBuildingError] = useState<string | null>(null);
  const [zoneError, setZoneError] = useState<string | null>(null);

  useEffect(() => {
    const loadBuildings = async () => {
      setBuildingLoading(true);
      setBuildingError(null);
      try {
        const response = await fetch(`${API_BASE_URL}/buildings`);
        if (!response.ok) {
          throw new Error(`Unable to load buildings (${response.status})`);
        }
        const data = await response.json();
        const normalized = Array.isArray(data) ? data : [];
        setBuildings(normalized);
        if (buildingId !== null && !normalized.some((item) => item.id === buildingId)) {
          setBuildingId(null);
        }
      } catch (error) {
        setBuildings([]);
        setBuildingError(error instanceof Error ? error.message : 'Unable to load buildings.');
      } finally {
        setBuildingLoading(false);
      }
    };

    loadBuildings();
  }, []);

  useEffect(() => {
    if (!buildingId) {
      setZones([]);
      setZoneId(null);
      setZoneError(null);
      return;
    }

    const loadZones = async () => {
      setZoneLoading(true);
      setZoneError(null);
      try {
        const response = await fetch(`${API_BASE_URL}/buildings/${buildingId}/zones`);
        if (!response.ok) {
          throw new Error(`Unable to load zones (${response.status})`);
        }
        const data = await response.json();
        const normalized = Array.isArray(data) ? data : [];
        setZones(normalized);
        if (zoneId !== null && !normalized.some((item) => item.id === zoneId)) {
          setZoneId(null);
        }
      } catch (error) {
        setZones([]);
        setZoneError(error instanceof Error ? error.message : 'Unable to load zones.');
      } finally {
        setZoneLoading(false);
      }
    };

    setZoneId(null);
    loadZones();
  }, [buildingId]);

  function handlePhoto(file: File | null) {
    setPhoto(file);
    if (!file) { setPreview(null); return; }
    const reader = new FileReader();
    reader.onload = (e) => setPreview(e.target?.result as string);
    reader.readAsDataURL(file);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!buildingId || !zoneId) {
      alert('Select a building and zone before submitting.');
      return;
    }
    setLoading(true);
    try {
      const fd = new FormData();
      fd.append('building_id', String(buildingId));
      fd.append('zone_id', String(zoneId));
      fd.append('severity', String(severity));
      if (leakType) fd.append('leak_type', leakType);
      if (description) fd.append('description', description);
      if (photo) fd.append('photo', photo, photo.name);
      const res = await reportLeak(fd);
      setResult(res);
      onCreated?.(res.incident_id);
    } catch (error) {
      console.error('report leak failed', error);
      alert(error instanceof Error ? error.message : 'Unable to submit leak report.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="report-panel">
      <div className="report-header">
        <p className="eyebrow">Citizen report</p>
        <h3>REPORT A LEAK</h3>
      </div>
      <form className="report-form" onSubmit={handleSubmit}>
        <label>
          <span>Building</span>
          <select
            value={buildingId ?? ''}
            onChange={(e) => setBuildingId(parseInt(e.target.value) || null)}
            disabled={buildingLoading || !!buildingError}
          >
            <option value="">{buildingLoading ? 'Loading buildings...' : 'Select'}</option>
            {buildings.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </select>
          {buildingError ? <small className="field-error">{buildingError}</small> : null}
        </label>
        <label>
          <span>Zone</span>
          <select
            value={zoneId ?? ''}
            onChange={(e) => setZoneId(parseInt(e.target.value) || null)}
            disabled={!buildingId || zoneLoading || zones.length === 0}
          >
            <option value="">{zoneLoading ? 'Loading zones...' : zones.length === 0 ? 'No zones available' : 'Select'}</option>
            {zones.map((z) => <option key={z.id} value={z.id}>{z.name}</option>)}
          </select>
          {zoneError ? <small className="field-error">{zoneError}</small> : null}
        </label>
        <label>
          <span>Severity</span>
          <div className="severity-row">
            <input type="range" min={1} max={5} value={severity} onChange={(e) => setSeverity(parseInt(e.target.value))} />
            <strong>{severity}</strong>
          </div>
        </label>
        <label>
          <span>Leak Type</span>
          <input value={leakType} onChange={(e) => setLeakType(e.target.value)} placeholder="Optional" />
        </label>
        <label>
          <span>Description</span>
          <textarea value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Describe the issue" rows={3} />
        </label>
        <label>
          <span>Photo</span>
          <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => handlePhoto(e.target.files?.[0] ?? null)} />
        </label>
        {preview ? <img src={preview} alt="Report preview" className="report-preview" /> : null}
        <button type="submit" className="primary-button" disabled={loading}>{loading ? 'Submitting...' : 'Submit report'}</button>
      </form>

      {result && (
        <div className="result-panel">
          <h4>USER REPORTED</h4>
          <div className="result-meta"><span>Incident</span><strong>#{result.incident_id}</strong></div>
          <div className="result-meta"><span>Classification</span><strong>{result.classification ?? 'unknown'}</strong></div>
          <div className="result-meta"><span>Confidence</span><strong>{result.confidence ?? 'n/a'}</strong></div>
          <div className="result-meta"><span>Priority</span><strong>{result.priority ?? '—'}</strong></div>
          <div className="result-meta"><span>Status</span><strong>{result.status ?? '—'}</strong></div>
        </div>
      )}
    </div>
  );
}
