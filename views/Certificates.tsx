import React, { useEffect, useState } from 'react';
import { getRankings } from '../services/dataService';
import { Gymnast } from '../types';

export const Certificates: React.FC = () => {
  const [rankings, setRankings] = useState<(Gymnast & { totalScore: number })[]>([]);
  const [templateImage, setTemplateImage] = useState<string | null>(null);

  useEffect(() => {
    const savedTemplate = localStorage.getItem('certificateTemplate');
    if (savedTemplate) {
      setTemplateImage(savedTemplate);
    }
    getRankings(100).then(setRankings);
  }, []);

  const handleImageUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      const reader = new FileReader();
      reader.onloadend = () => {
        const base64String = reader.result as string;
        setTemplateImage(base64String);
        localStorage.setItem('certificateTemplate', base64String);
      };
      reader.readAsDataURL(file);
    }
  };

  const removeTemplate = () => {
    setTemplateImage(null);
    localStorage.removeItem('certificateTemplate');
  };

  return (
    <div className="bg-gray-100 min-h-screen p-8 print:p-0 print:bg-white">
      <div className="max-w-4xl mx-auto space-y-8 print:space-y-0">
        <div className="flex justify-between items-center print:hidden mb-8">
          <h2 className="text-2xl font-bold text-gray-800">Urkunden</h2>
          <div className="flex gap-4 items-center">
            <div className="relative">
              <input 
                type="file" 
                accept="image/*" 
                onChange={handleImageUpload}
                className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                title="Vorlage hochladen"
              />
              <button className="bg-gray-200 hover:bg-gray-300 text-gray-800 px-4 py-2 rounded-lg font-medium">
                Vorlage hochladen
              </button>
            </div>
            {templateImage && (
              <button 
                onClick={removeTemplate}
                className="bg-red-100 hover:bg-red-200 text-red-800 px-4 py-2 rounded-lg font-medium"
              >
                Vorlage entfernen
              </button>
            )}
            <button 
              onClick={() => window.print()}
              className="bg-blue-600 hover:bg-blue-700 text-white px-6 py-2 rounded-lg font-bold"
            >
              Alle Drucken
            </button>
          </div>
        </div>

        {rankings.map((gymnast, idx) => (
          <div 
            key={gymnast.id} 
            className={`bg-white p-12 text-center relative overflow-hidden print:h-screen print:flex print:flex-col print:justify-center print:break-after-page ${
              !templateImage 
                ? 'rounded-xl shadow-xl border-8 border-double border-blue-800 print:shadow-none print:border-8 print:rounded-none' 
                : 'shadow-xl print:shadow-none print:border-0'
            }`}
            style={{ 
              minHeight: '297mm',
              backgroundImage: templateImage ? `url(${templateImage})` : 'none',
              backgroundSize: 'cover',
              backgroundPosition: 'center',
              backgroundRepeat: 'no-repeat',
              WebkitPrintColorAdjust: 'exact',
              printColorAdjust: 'exact'
            }}
          >
            {/* Decorative elements */}
            {!templateImage && (
              <>
                <div className="absolute top-0 left-0 w-32 h-32 bg-blue-100 rounded-br-full opacity-50"></div>
                <div className="absolute bottom-0 right-0 w-32 h-32 bg-yellow-100 rounded-tl-full opacity-50"></div>
              </>
            )}
            
            <div className="relative z-10 space-y-12">
              <div>
                <h1 className="text-5xl font-serif text-blue-900 tracking-widest uppercase mb-4">Urkunde</h1>
                <div className="w-24 h-1 bg-yellow-500 mx-auto"></div>
              </div>

              <div className="space-y-4">
                <p className="text-xl text-gray-600 italic">für hervorragende Leistungen beim</p>
                <h2 className="text-3xl font-bold text-gray-800">Turnwettkampf 2026</h2>
              </div>

              <div className="space-y-6 py-8">
                <p className="text-2xl text-gray-700">Wir gratulieren</p>
                <h3 className="text-5xl font-bold text-blue-800">{gymnast.name}</h3>
                <p className="text-xl text-gray-600">vom {gymnast.club}</p>
              </div>

              <div className="bg-blue-50/90 py-6 px-12 rounded-full inline-block border border-blue-100">
                <p className="text-2xl text-gray-800">
                  zum <span className="font-bold text-3xl text-blue-900">{idx + 1}. Platz</span>
                </p>
                <p className="text-lg text-gray-600 mt-2">
                  mit {gymnast.totalScore.toFixed(2)} Punkten
                </p>
              </div>

              <div className="flex justify-between items-end pt-24 px-12">
                <div className="text-center">
                  <div className="w-48 h-px bg-gray-400 mb-2"></div>
                  <p className="text-sm text-gray-500 font-medium">Wettkampfleitung</p>
                </div>
                <div className="text-center">
                  <div className="w-48 h-px bg-gray-400 mb-2"></div>
                  <p className="text-sm text-gray-500 font-medium">Oberkampfrichter</p>
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
