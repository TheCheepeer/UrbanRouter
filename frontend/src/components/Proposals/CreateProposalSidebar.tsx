import { useState } from 'react';
import { createPortal } from 'react-dom';
import { HexColorPicker } from 'react-colorful';
import { X } from 'lucide-react';

export interface RouteNode {
  id: string;
  type: 'vertex' | 'anchor';
  lng: number;
  lat: number;
  pathFromPrevious?: [number, number][]; // LineString coords connecting previous node to this one
  isSharp?: boolean; // Se verdadeiro, ignora as ruas (linha reta) neste segmento
  name?: string; // Nome editável da estação
}

interface SidebarProps {
  onPublish: (proposal: any) => void;
  stationsIda: RouteNode[];
  stationsVolta: RouteNode[];
  onCancel: () => void;
  direction: 'ida' | 'volta';
  setDirection: (dir: 'ida' | 'volta') => void;
  sameReturnRoute: boolean;
  setSameReturnRoute: (val: boolean) => void;
  onUpdateStationName: (direction: 'ida' | 'volta', id: string, name: string) => void;
  lineColor: string;
  setLineColor: (color: string) => void;
}

const PRESET_COLORS = [
  '#3b82f6', // Blue
  '#10b981', // Emerald
  '#ef4444', // Red
  '#a855f7', // Purple
  '#f97316', // Orange
  '#eab308', // Yellow
  '#ec4899', // Pink
  '#6366f1', // Indigo
  '#06b6d4', // Cyan
  '#84cc16', // Lime
];

export function CreateProposalSidebar({ 
  onPublish, stationsIda, stationsVolta, onCancel, 
  direction, setDirection, sameReturnRoute, setSameReturnRoute, onUpdateStationName,
  lineColor, setLineColor
}: SidebarProps) {
  const [name, setName] = useState('');
  const [modal, setModal] = useState('onibus');
  const [justification, setJustification] = useState('');
  const [isColorModalOpen, setIsColorModalOpen] = useState(false);

  return (
    <div className="absolute top-0 right-0 w-80 h-full bg-gray-900/95 backdrop-blur-md border-l border-gray-700/50 flex flex-col z-20 text-white shadow-2xl pointer-events-auto">
      <div className="p-4 border-b border-gray-700/50 flex justify-between items-center">
        <h2 className="text-lg font-bold bg-clip-text text-transparent bg-gradient-to-r from-blue-400 to-indigo-400">Nova Linha</h2>
        <button onClick={onCancel} className="text-gray-400 hover:text-red-400 text-xl font-bold leading-none">&times;</button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        <div>
          <label className="block text-xs font-semibold text-gray-400 mb-1">Nome da Linha</label>
          <input 
            type="text" 
            value={name} 
            onChange={(e) => setName(e.target.value)} 
            placeholder="Ex: Expresso Leste"
            className="w-full bg-gray-800 border border-gray-700 rounded p-2 text-sm focus:outline-none focus:border-blue-500"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-gray-400 mb-1">Modal</label>
          <select 
            value={modal} 
            onChange={(e) => setModal(e.target.value)}
            className="w-full bg-gray-800 border border-gray-700 rounded p-2 text-sm focus:outline-none focus:border-blue-500"
          >
            <option value="onibus">Ônibus</option>
            <option value="metro">Metrô</option>
            <option value="brt">BRT</option>
            <option value="vlt">VLT</option>
            <option value="trem">Trem</option>
          </select>
        </div>

        <div>
          <label className="block text-xs font-semibold text-gray-400 mb-2">Cor da Linha</label>
          <div className="flex flex-wrap gap-2">
            {PRESET_COLORS.map(c => (
              <button
                key={c}
                onClick={() => setLineColor(c)}
                className={`w-7 h-7 rounded-full flex-shrink-0 border-2 transition-all ${lineColor === c ? 'border-white scale-110 shadow-[0_0_10px_rgba(255,255,255,0.3)]' : 'border-transparent hover:scale-110 opacity-70 hover:opacity-100'}`}
                style={{ backgroundColor: c }}
              />
            ))}
            <button 
              onClick={() => setIsColorModalOpen(true)}
              className="w-7 h-7 rounded-full border-2 border-dashed border-gray-500 hover:border-gray-300 flex items-center justify-center cursor-pointer opacity-70 hover:opacity-100 transition-colors bg-gray-800"
            >
              <span className="text-gray-400 text-xs text-center leading-none font-bold">+</span>
            </button>
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-gray-400 mb-2">Sentido de Edição</label>
          
          <div className="flex items-center gap-2 mb-2">
            <input 
              type="checkbox" 
              id="sameRoute" 
              checked={sameReturnRoute} 
              onChange={(e) => {
                setSameReturnRoute(e.target.checked);
                if (e.target.checked && direction === 'volta') setDirection('ida');
              }}
              className="rounded bg-gray-800 border-gray-600 text-blue-500 focus:ring-blue-500"
            />
            <label htmlFor="sameRoute" className="text-xs text-gray-300 cursor-pointer">Trajeto de Volta é idêntico à Ida</label>
          </div>

          <div className="flex bg-gray-800 rounded p-1">
            <button 
              className={`flex-1 py-1 text-sm rounded transition-colors ${direction === 'ida' ? 'bg-blue-600 text-white font-medium' : 'text-gray-400 hover:bg-gray-700'}`}
              onClick={() => setDirection('ida')}
            >
              Ida
            </button>
            <button 
              disabled={sameReturnRoute}
              className={`flex-1 py-1 text-sm rounded transition-colors ${direction === 'volta' ? 'bg-blue-600 text-white font-medium' : 'text-gray-400 hover:bg-gray-700 disabled:opacity-30 disabled:hover:bg-transparent'}`}
              onClick={() => setDirection('volta')}
            >
              Volta
            </button>
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-gray-400 mb-1">Estações ({direction === 'ida' ? 'Ida' : 'Volta'})</label>
          <div className="bg-gray-800 rounded p-2 min-h-[100px] border border-gray-700/50 max-h-40 overflow-y-auto">
            {direction === 'ida' ? (
                stationsIda.length === 0 ? <p className="text-xs text-gray-500 text-center mt-6">Use a ferramenta de Vértice para adicionar estações.</p> :
                <ul className="space-y-1">
                  {stationsIda.map((st, i) => (
                    <li key={st.id} className="text-xs flex items-center gap-2 bg-gray-900/50 p-1.5 rounded focus-within:ring-1 focus-within:ring-blue-500">
                      <span className="w-5 h-5 flex-shrink-0 rounded-full bg-blue-900/80 text-blue-400 flex items-center justify-center font-bold">{i+1}</span>
                      <input 
                        type="text" 
                        value={st.name !== undefined ? st.name : `Estação ${i+1}`}
                        onChange={(e) => onUpdateStationName('ida', st.id, e.target.value)}
                        className="bg-transparent border-none focus:outline-none focus:ring-0 text-white w-full truncate"
                      />
                    </li>
                  ))}
                </ul>
            ) : (
                stationsVolta.length === 0 ? <p className="text-xs text-gray-500 text-center mt-6">Use a ferramenta de Vértice para adicionar estações.</p> :
                <ul className="space-y-1">
                  {stationsVolta.map((st, i) => (
                    <li key={st.id} className="text-xs flex items-center gap-2 bg-gray-900/50 p-1.5 rounded focus-within:ring-1 focus-within:ring-emerald-500">
                      <span className="w-5 h-5 flex-shrink-0 rounded-full bg-emerald-900/80 text-emerald-400 flex items-center justify-center font-bold">{i+1}</span>
                      <input 
                        type="text" 
                        value={st.name !== undefined ? st.name : `Estação ${i+1}`}
                        onChange={(e) => onUpdateStationName('volta', st.id, e.target.value)}
                        className="bg-transparent border-none focus:outline-none focus:ring-0 text-white w-full truncate"
                      />
                    </li>
                  ))}
                </ul>
            )}
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-gray-400 mb-1">Justificativa Social</label>
          <textarea 
            value={justification} 
            onChange={(e) => setJustification(e.target.value)}
            placeholder="Por que essa linha é necessária para a população?"
            rows={4}
            className="w-full bg-gray-800 border border-gray-700 rounded p-2 text-sm focus:outline-none focus:border-blue-500 resize-none"
          />
        </div>
      </div>

      <div className="p-4 border-t border-gray-700/50 bg-gray-800/50">
        <button 
          onClick={() => onPublish({ name, modal, justification, stationsIda, stationsVolta, sameReturnRoute, lineColor })}
          className="w-full text-white font-bold py-2 px-4 rounded transition-all shadow-lg hover:brightness-110"
          style={{ backgroundColor: lineColor }}
        >
          Publicar Proposta
        </button>
      </div>

      {isColorModalOpen && createPortal(
        <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 animate-in fade-in duration-200">
          <div className="absolute inset-0" onClick={() => setIsColorModalOpen(false)} />
          
          <div className="relative w-full max-w-sm bg-gray-900 rounded-2xl shadow-2xl flex flex-col border border-gray-700">
            {/* Header */}
            <div className="flex items-center justify-between p-4 border-b border-gray-800 bg-gray-800/50 rounded-t-2xl">
              <h2 className="font-bold text-lg text-white">Cor Personalizada</h2>
              <button
                onClick={() => setIsColorModalOpen(false)}
                className="p-1.5 text-gray-400 hover:text-red-400 hover:bg-red-400/10 rounded-full transition-colors"
              >
                <X size={20} />
              </button>
            </div>

            {/* Body */}
            <div className="p-5 flex flex-col gap-6 items-center">
              <HexColorPicker
                color={lineColor}
                onChange={setLineColor}
                style={{ width: "100%", height: "200px" }}
              />
              
              <div className="flex items-center gap-3 w-full justify-center bg-gray-800 p-3 rounded-xl border border-gray-700">
                <div
                  className="w-8 h-8 rounded-lg flex-shrink-0 border border-gray-600 shadow-sm"
                  style={{ backgroundColor: lineColor }}
                />
                <span className="font-mono text-sm text-gray-300 uppercase tracking-widest font-bold">
                  {lineColor}
                </span>
              </div>
            </div>
          </div>
        </div>,
        document.body
      )}
    </div>
  );
}
