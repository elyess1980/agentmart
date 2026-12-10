AgentMart

AgentMart is a local prototype that sells cited answers to AI agents using
simulated micro-payments. An agent asks a question, the system finds the
answer in a local document corpus, returns it with its sources, and charges
a small simulated fee. No real money and no blockchain are used.

What it does

question
-> API-key authentication (one key per buyer)
-> balance and daily-cap check
-> BM25 retrieval over a local corpus
-> extractive cited answer
-> charge only if an answer was found
-> payment receipt + audit log
-> JSON response