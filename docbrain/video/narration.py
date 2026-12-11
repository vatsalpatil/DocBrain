"""Narration for the tutorial video: one block per scene. Voice: Microsoft neural 'Ava' (en-US-AvaNeural)."""
VOICE = "en-US-AvaNeural"
RATE = "-3%"
SCENES = [
    ("title", "Welcome to DocBrain. Your files, your questions, and real answers, with the sources to prove it. Even in Hindi and Gujarati. Let me show you everything it can do."),
    ("data", "It starts with your data. Drop in PDFs, Word documents, spreadsheets, slides, text, images, even audio and video, up to fifty megabytes each. Everything is organized in nested folders, and the built in viewer opens each file the way it was meant to be seen, like this table."),
    ("chat", "Now the fun part. Just ask a question in plain language. Watch the steps: DocBrain understands the question, searches your files, reads the best matches, and writes the answer, with the source file shown as a badge. You get the key numbers, a chart, and a clear explanation."),
    ("scope", "You decide what it works on. Open the picker, browse your folders like a tree, and tick a folder or single files. Here I choose the sales folder and ask for the gross margin. It builds K P I cards and a chart, using the exact figures from the file."),
    ("download", "Need the result as a file? Just say so. You get Excel or C S V by default, and P D F, Word, or slides on request."),
    ("web", "Want more than your own files? Turn on the globe, or just say, search the web. DocBrain adds fresh results from the internet next to your data, and links them right under the answer."),
    ("voice", "New in the Voice Lab: pick Hindi, Gujarati or English, then record or upload a voice. DocBrain writes what was said in its own script, Gujarati in Gujarati letters and Hindi in Devanagari, and translates every line into English underneath."),
    ("tone", "And it listens to how it was said. It measures pitch, loudness, pace and pauses, adds the meaning of the words, and shows an emotion for every sentence on a timeline you can click to replay. Here the customer says everything is fine, but the voice sounds low and flat, and DocBrain points it out."),
    ("memory", "DocBrain also learns. After a good answer it keeps a short note, so related questions in a new chat start from what it already found. You can read, delete, or switch these notes off in Settings, where you also see what is stored and how it's used."),
    ("mcp", "It plays well with other A I apps. Add your DocBrain address as an M C P server in Claude, sign in once in the browser, and Claude can search and ask your documents directly."),
    ("how", "The How it works page shows the whole system as a living map. Pick a tour, and watch a question travel from the chat, through search and memory, to the A I model, and back."),
    ("outro", "Getting started takes one command. Clone the repo, run python run dot p y, and open your browser. DocBrain. Ask your data anything."),
]

# Kept for later: the Hindi-question scene needs the AI service to be available while recording (the free daily limit was reached), so it is not in the current video.
OPTIONAL_SCENES = [
    ("hindiq", "You can even ask in your own language. I ask in Hindi, about English documents. DocBrain translates the question for the search, then answers back in Hindi, and the Listen button can read the answer aloud."),
]
