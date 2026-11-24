import React from 'react';
import { AlertTriangle, RotateCw } from 'lucide-react';

/**
 * Last line of defence: a screen that crashes while rendering shows a reload button
 * instead of a blank page (a judge must be able to get back to the pad on their own).
 */
export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: unknown) {
    console.error('Screen crashed', error);
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div role="alert" className="min-h-screen bg-gray-100 flex items-center justify-center p-4">
        <div className="bg-white rounded-2xl shadow-lg p-6 max-w-sm w-full text-center flex flex-col items-center gap-3">
          <AlertTriangle className="w-10 h-10 text-amber-500" aria-hidden />
          <h1 className="text-lg font-bold text-gray-900">Etwas ist schiefgelaufen</h1>
          <p className="text-sm text-gray-600">Eingaben, die schon gesendet wurden, sind gespeichert. Bitte die Seite neu laden.</p>
          <button type="button" onClick={() => window.location.reload()}
            className="mt-2 inline-flex items-center justify-center gap-2 min-h-[48px] w-full rounded-lg bg-blue-700 px-4 font-semibold text-white hover:bg-blue-800">
            <RotateCw className="w-5 h-5" aria-hidden /> Neu laden
          </button>
        </div>
      </div>
    );
  }
}
