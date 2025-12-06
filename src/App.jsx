import React from 'react';
import { Linkedin, Mail, ArrowRight, Layers, TrendingUp, Wrench } from 'lucide-react';

function App() {
    return (
        <div className="min-h-screen bg-background text-text font-sans selection:bg-accent selection:text-white">
            {/* Hero Section */}
            <header className="px-6 py-20 md:py-32 max-w-4xl mx-auto">
                <div className="space-y-6 animate-fade-in">
                    <h1 className="text-4xl md:text-6xl font-serif font-bold text-text tracking-tight">
                        Aristarkh Manchuliantsev
                    </h1>
                    <p className="text-xl md:text-2xl text-accent font-medium">
                        Operations & Growth. Aspiring COO.
                    </p>
                    <p className="text-lg md:text-xl text-gray-600 max-w-2xl leading-relaxed">
                        Transforming chaotic ideas into structured, high-performing workflows.
                    </p>

                    <div className="flex gap-4 pt-4">
                        <a
                            href="https://www.linkedin.com/in/aristarkh-manchuliantcev/"
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-2 px-6 py-3 bg-text text-white rounded-lg hover:bg-gray-800 transition-colors duration-300"
                        >
                            <Linkedin size={20} />
                            <span>Let's Connect</span>
                        </a>
                        <a
                            href="mailto:aristarkh.manch@gmail.com"
                            className="inline-flex items-center gap-2 px-6 py-3 border border-gray-300 rounded-lg hover:border-accent hover:text-accent transition-colors duration-300"
                        >
                            <Mail size={20} />
                            <span>Email Me</span>
                        </a>
                    </div>
                </div>
            </header>

            <main className="px-6 pb-20 max-w-4xl mx-auto space-y-24">
                {/* About Section */}
                <section className="space-y-8">
                    <h2 className="text-2xl md:text-3xl font-serif font-bold text-text border-b border-gray-200 pb-4">
                        About
                    </h2>
                    <div className="prose prose-lg text-gray-600 leading-relaxed">
                        <p>
                            I am an operations professional focused on team rhythm and execution. My journey began in fast-paced retail management, where I learned to keep teams calm under pressure and ensure service runs like clockwork.
                        </p>
                        <p className="mt-4">
                            Recently, I transitioned into the startup world in San Francisco, co-leading projects from MVP concept to launch. Whether organizing a coffee shop floor or architecting a B2B lead generation campaign, my goal remains the same: to build systems that allow people to do their best work.
                        </p>
                    </div>
                </section>

                {/* Core Competencies */}
                <section className="space-y-8">
                    <h2 className="text-2xl md:text-3xl font-serif font-bold text-text border-b border-gray-200 pb-4">
                        Core Competencies
                    </h2>
                    <div className="grid md:grid-cols-3 gap-6">
                        {/* Card 1 */}
                        <div className="bg-surface p-6 rounded-xl shadow-sm hover:shadow-md transition-shadow duration-300 border border-gray-100">
                            <div className="w-12 h-12 bg-background rounded-lg flex items-center justify-center mb-4 text-accent">
                                <Layers size={24} />
                            </div>
                            <h3 className="text-xl font-bold mb-3 font-serif">Operational Leadership</h3>
                            <p className="text-gray-600 text-sm leading-relaxed">
                                Team coordination, shift management, and conflict de-escalation. I specialize in setting clear tasks and maintaining high morale during peak loads.
                            </p>
                        </div>

                        {/* Card 2 */}
                        <div className="bg-surface p-6 rounded-xl shadow-sm hover:shadow-md transition-shadow duration-300 border border-gray-100">
                            <div className="w-12 h-12 bg-background rounded-lg flex items-center justify-center mb-4 text-accent">
                                <TrendingUp size={24} />
                            </div>
                            <h3 className="text-xl font-bold mb-3 font-serif">Startup Growth</h3>
                            <p className="text-gray-600 text-sm leading-relaxed">
                                Full-cycle MVP development, audience research, and go-to-market strategy. Experienced in creating investor pitch decks and running outbound experiments.
                            </p>
                        </div>

                        {/* Card 3 */}
                        <div className="bg-surface p-6 rounded-xl shadow-sm hover:shadow-md transition-shadow duration-300 border border-gray-100">
                            <div className="w-12 h-12 bg-background rounded-lg flex items-center justify-center mb-4 text-accent">
                                <Wrench size={24} />
                            </div>
                            <h3 className="text-xl font-bold mb-3 font-serif">Tech & Tools</h3>
                            <p className="text-gray-600 text-sm leading-relaxed">
                                Proficient in leveraging automation and design tools: Apollo.io, Dripify, LinkedIn Sales Navigator, and Figma. Quickly adaptable to new POS and CRM systems.
                            </p>
                        </div>
                    </div>
                </section>

                {/* Contact Section */}
                <section className="space-y-8">
                    <h2 className="text-2xl md:text-3xl font-serif font-bold text-text border-b border-gray-200 pb-4">
                        Get in Touch
                    </h2>
                    <div className="bg-surface p-8 rounded-xl border border-gray-100 flex flex-col md:flex-row items-center justify-between gap-6">
                        <div>
                            <h3 className="text-xl font-bold mb-2 font-serif">Ready to collaborate?</h3>
                            <p className="text-gray-600">
                                I'm always open to discussing new opportunities and operational challenges.
                            </p>
                        </div>
                        <div className="flex gap-4">
                            <a
                                href="https://www.linkedin.com/in/aristarkh-manchuliantcev/"
                                target="_blank"
                                rel="noopener noreferrer"
                                className="p-3 bg-gray-100 rounded-full text-gray-700 hover:bg-accent hover:text-white transition-colors duration-300"
                                aria-label="LinkedIn"
                            >
                                <Linkedin size={24} />
                            </a>
                            <a
                                href="mailto:aristarkh.manch@gmail.com"
                                className="p-3 bg-gray-100 rounded-full text-gray-700 hover:bg-accent hover:text-white transition-colors duration-300"
                                aria-label="Email"
                            >
                                <Mail size={24} />
                            </a>
                        </div>
                    </div>
                </section>
            </main>

            <footer className="py-8 text-center text-gray-400 text-sm">
                <p>© {new Date().getFullYear()} Aristarkh Manchuliantsev. All rights reserved.</p>
            </footer>
        </div>
    );
}

export default App;
