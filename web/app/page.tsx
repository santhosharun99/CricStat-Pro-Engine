'use client';

import { useState } from 'react';
import { Send, Bot, User, BarChart3 } from 'lucide-react';
import { motion } from 'framer-motion';

export default function Home() {
  const [query, setQuery] = useState('');
  const [messages, setMessages] = useState([
    { role: 'bot', text: 'Hello! I am CricStat AI. Ask me anything about cricket history.' }
  ]);
  const [loading, setLoading] = useState(false);

  const handleSearch = async () => {
    if (!query) return;

    // 1. Add User Message immediately
    const newMessages = [...messages, { role: 'user', text: query }];
    setMessages(newMessages);
    
    // Store the query to send, then clear input
    const currentQuery = query;
    setQuery('');
    setLoading(true);

    try {
      // 2. REAL BACKEND CONNECTION
      // We send the question to our Python API (FastAPI) running on port 8000
      const response = await fetch('http://127.0.0.1:8000/ask', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ question: currentQuery }),
      });

      if (!response.ok) {
        throw new Error('Network response was not ok');
      }

      const data = await response.json();

      // 3. Update Chat with AI Answer
      setMessages([
        ...newMessages,
        { role: 'bot', text: data.answer }
      ]);
      
    } catch (error) {
      console.error("Error fetching data:", error);
      setMessages([
        ...newMessages,
        { role: 'bot', text: "⚠️ Error: I couldn't reach the backend. Make sure 'api.py' is running! (python api.py)" }
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="flex min-h-screen flex-col bg-slate-950 text-slate-100">
      {/* HEADER */}
      <header className="flex items-center gap-2 border-b border-slate-800 bg-slate-900/50 p-4 backdrop-blur-md">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600 shadow-lg shadow-blue-500/20">
          <BarChart3 className="h-6 w-6 text-white" />
        </div>
        <div>
          <h1 className="text-lg font-bold tracking-tight">CricStat Agent</h1>
          <p className="text-xs text-slate-400">Powered by Gemini 1.5 & Supabase</p>
        </div>
      </header>

      {/* CHAT AREA */}
      <div className="flex-1 overflow-y-auto p-4 space-y-6">
        {messages.map((msg, idx) => (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            key={idx}
            className={`flex gap-4 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}
          >
            {/* Avatar */}
            <div className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${
              msg.role === 'user' ? 'bg-slate-700' : 'bg-blue-600'
            }`}>
              {msg.role === 'user' ? <User size={16} /> : <Bot size={16} />}
            </div>

            {/* Bubble */}
            <div className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-md ${
              msg.role === 'user' 
                ? 'bg-slate-800 text-slate-100' 
                : 'bg-white/5 border border-white/10 text-slate-200'
            }`}>
              {msg.text}
            </div>
          </motion.div>
        ))}
        
        {loading && (
          <div className="flex items-center gap-2 text-xs text-slate-500 ml-12">
            <span className="animate-pulse">●</span>
            <span className="animate-pulse delay-150">●</span>
            <span className="animate-pulse delay-300">●</span>
            Thinking...
          </div>
        )}
      </div>

      {/* INPUT AREA */}
      <div className="p-4 border-t border-slate-800 bg-slate-900">
        <div className="relative mx-auto max-w-2xl">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
            placeholder="Ask a question (e.g., 'Who has the best strike rate in IPL death overs?')"
            className="w-full rounded-xl border border-slate-700 bg-slate-800 py-3 pl-4 pr-12 text-sm text-slate-200 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          />
          <button
            onClick={handleSearch}
            className="absolute right-2 top-2 rounded-lg bg-blue-600 p-1.5 text-white hover:bg-blue-500 transition-colors"
          >
            <Send size={16} />
          </button>
        </div>
      </div>
    </main>
  );
}