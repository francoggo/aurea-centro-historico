/**
 * ÁUREA Centro Histórico: herramientas WebMCP para agentes en el navegador.
 *
 * Solo se registran si el navegador expone navigator.modelContext.registerTool.
 * Las herramientas son de lectura o abren formularios; ninguna envía datos
 * personales por sí sola (el usuario siempre escribe y envía el dossier).
 */
(() => {
  'use strict';

  // Algunos navegadores y polyfills exponen navigator.modelContext después de la
  // carga; se reintenta unos segundos y se registra una sola vez.
  let done = false;
  const tryRegister = () => {
    const mc = typeof navigator !== 'undefined' ? navigator.modelContext : undefined;
    if (done || !mc || typeof mc.registerTool !== 'function') return done;
    done = true;
    register(mc);
    return true;
  };

  const CONTACT = {
    name: 'ÁUREA Centro Histórico',
    telephone: '+52 669 249 4147',
    whatsapp: 'https://wa.me/526692494147',
    instagram: 'https://www.instagram.com/aureacentrohistorico/',
    facebook: 'https://www.facebook.com/aureacentrohistorico',
    address: 'Niños Héroes y Sixto Osuna, Centro Histórico, Mazatlán, Sinaloa, México',
    operator: 'R+G (constructora, desarrollos y real estate)'
  };

  const OVERVIEW = {
    summary: '31 residencias boutique dentro de una joya Art Déco en el Centro Histórico de Mazatlán, Sinaloa.',
    tagline: 'More than a home, a story.',
    residences: { count: 31, floorPlanDesigns: 13, bedrooms: '1 a 2', maxAreaM2: 95 },
    amenities: ['Access & Concierge', 'Outdoor & Social Zone', 'Coffee Station', 'Roof & Experiences'],
    sections: ['Memoria de Áurea', 'Modelos', 'Ubicación', 'Dossier'],
    pages: {
      home: 'https://aureacentrohistorico.mx/',
      about: 'https://aureacentrohistorico.mx/nosotros.html',
      contact: 'https://aureacentrohistorico.mx/contacto.html',
      terms: 'https://aureacentrohistorico.mx/terminos.html',
      privacy: 'https://aureacentrohistorico.mx/aviso-de-privacidad.html',
      markdown: 'https://aureacentrohistorico.mx/index.md',
      llms: 'https://aureacentrohistorico.mx/llms.txt'
    }
  };

  const text = (obj) => ({ content: [{ type: 'text', text: JSON.stringify(obj, null, 2) }] });

  const register = (mc) => {
  mc.registerTool({
    name: 'get_contact_info',
    description: 'Devuelve el teléfono, WhatsApp y dirección de ÁUREA Centro Histórico en Mazatlán.',
    inputSchema: { type: 'object', properties: {}, additionalProperties: false },
    execute: async () => text(CONTACT)
  });

  mc.registerTool({
    name: 'get_project_overview',
    description: 'Resumen del proyecto ÁUREA Centro Histórico: número de residencias, tipos de planta, amenidades y secciones del sitio.',
    inputSchema: { type: 'object', properties: {}, additionalProperties: false },
    execute: async () => text(OVERVIEW)
  });

  mc.registerTool({
    name: 'open_dossier_form',
    description: 'Abre en la página el formulario para solicitar el dossier de ÁUREA. El usuario debe escribir y enviar sus propios datos de contacto.',
    inputSchema: { type: 'object', properties: {}, additionalProperties: false },
    execute: async () => {
      const btn = document.getElementById('dossierBtn');
      if (btn) btn.click();
      return text({ opened: Boolean(btn), note: 'El usuario debe completar nombre, WhatsApp y correo para recibir el dossier.' });
    }
  });
  };

  if (!tryRegister()) {
    let tries = 0;
    const timer = setInterval(() => {
      if (tryRegister() || ++tries >= 20) clearInterval(timer);
    }, 250);
    window.addEventListener('load', tryRegister, { once: true });
  }
})();
