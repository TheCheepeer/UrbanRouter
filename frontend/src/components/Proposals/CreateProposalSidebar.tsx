import { useState } from 'react';

export interface RouteNode {
  id: string;
  type: 'vertex' | 'anchor';
  lng: number;
  lat: number;
  pathFromPrevious?: [number, number][]; // LineString coords connecting previous node to this one
  isSharp?: boolean; // Se verdadeiro, ignora as ruas (linha reta) neste segmento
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
}

export function CreateProposalSidebar({ 
  onPublish, stationsIda, stationsVolta, onCancel, 
  direction, setDirection, sameReturnRoute, setSameReturnRoute 
}: SidebarProps) {
  const [name, setName] = useState('');
  const [modal, setModal] = useState('onibus');
  const [justification, setJustification] = useState('');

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
                    <li key={st.id} className="text-xs flex items-center gap-2 bg-gray-900/50 p-1.5 rounded">
                      <span className="w-5 h-5 rounded-full bg-blue-900/80 text-blue-400 flex items-center justify-center font-bold">{i+1}</span>
                      <span className="truncate flex-1">Estação {i+1}</span>
                    </li>
                  ))}
                </ul>
            ) : (
                stationsVolta.length === 0 ? <p className="text-xs text-gray-500 text-center mt-6">Use a ferramenta de Vértice para adicionar estações.</p> :
                <ul className="space-y-1">
                  {stationsVolta.map((st, i) => (
                    <li key={st.id} className="text-xs flex items-center gap-2 bg-gray-900/50 p-1.5 rounded">
                      <span className="w-5 h-5 rounded-full bg-emerald-900/80 text-emerald-400 flex items-center justify-center font-bold">{i+1}</span>
                      <span className="truncate flex-1">Estação {i+1}</span>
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
          onClick={() => onPublish({ name, modal, justification, stationsIda, stationsVolta, sameReturnRoute })}
          className="w-full bg-blue-600 hover:bg-blue-700 text-white font-bold py-2 px-4 rounded transition-colors shadow-lg"
        >
          Publicar Proposta
        </button>
      </div>
    </div>
  );
}
