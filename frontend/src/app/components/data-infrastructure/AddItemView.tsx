import React, { useState } from 'react';

interface AddItemViewProps {
    onBack: () => void;
    onSave: () => void;
    /** Opens the real document/image upload modal (Firebase + vault backend). */
    onOpenUploadModal?: () => void;
}

export function AddItemView({ onBack, onSave, onOpenUploadModal }: AddItemViewProps) {
    const [step, setStep] = useState<1 | 2 | 3>(1);
    const [activeCategory, setActiveCategory] = useState('Appliance');

    const categories = [
        { name: 'Appliance', emoji: '🍳' },
        { name: 'Furniture', emoji: '🪑' },
        { name: 'Electrical', emoji: '💡' },
        { name: 'Plumbing', emoji: '🚿' },
        { name: 'Tools', emoji: '🔧' },
        { name: 'Other', emoji: '📦' }
    ];

    return (
        <div className="w-full min-h-[calc(100vh-61px)] flex flex-col">
            {/* Topbar */}
            <div className="flex items-center justify-between p-3.5 px-5 border-b border-border bg-background sticky top-[61px] z-50 shrink-0">
                <button
                    type="button"
                    onClick={step === 1 ? onBack : () => setStep((s) => Math.max(1, s - 1) as 1 | 2 | 3)}
                    className="w-[34px] h-[34px] rounded-[9px] bg-surface-2 border border-border grid place-items-center text-soft hover:border-primary hover:text-primary transition-all shrink-0 cursor-pointer"
                >
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.3"><path d="m15 18-6-6 6-6" /></svg>
                </button>
                <span className="text-[0.92rem] font-bold text-foreground">Add New Item</span>
                <div className="w-[34px] shrink-0" aria-hidden />
            </div>

            <div className="flex-1 pt-5 px-5 pb-24 w-full max-w-[430px] mx-auto animate-in fade-in slide-in-from-bottom-2 duration-300">

                {/* Step Indicator */}
                <div className="flex items-center mb-[22px]">
                    <div className="flex flex-col items-center gap-[5px] flex-1">
                        <div className={`w-[28px] h-[28px] rounded-full grid place-items-center text-[0.72rem] font-extrabold transition-all ${step > 1 ? 'bg-primary text-primary-foreground' : step === 1 ? 'bg-primary/[0.18] border-2 border-primary text-primary' : 'bg-surface-2 border border-border text-muted-foreground'}`}>1</div>
                        <div className={`text-[0.62rem] font-bold text-center whitespace-nowrap ${step === 1 ? 'text-primary' : 'text-muted-foreground'}`}>Upload</div>
                    </div>
                    <div className={`flex-1 h-[1px] mb-5 ${step > 1 ? 'bg-primary' : 'bg-border'}`} />

                    <div className="flex flex-col items-center gap-[5px] flex-1">
                        <div className={`w-[28px] h-[28px] rounded-full grid place-items-center text-[0.72rem] font-extrabold transition-all ${step > 2 ? 'bg-primary text-primary-foreground' : step === 2 ? 'bg-primary/[0.18] border-2 border-primary text-primary' : 'bg-surface-2 border border-border text-muted-foreground'}`}>2</div>
                        <div className={`text-[0.62rem] font-bold text-center whitespace-nowrap ${step === 2 ? 'text-primary' : 'text-muted-foreground'}`}>Details</div>
                    </div>
                    <div className={`flex-1 h-[1px] mb-5 ${step > 2 ? 'bg-primary' : 'bg-border'}`} />

                    <div className="flex flex-col items-center gap-[5px] flex-1">
                        <div className={`w-[28px] h-[28px] rounded-full grid place-items-center text-[0.72rem] font-extrabold transition-all ${step === 3 ? 'bg-primary/[0.18] border-2 border-primary text-primary' : 'bg-surface-2 border border-border text-muted-foreground'}`}>3</div>
                        <div className={`text-[0.62rem] font-bold text-center whitespace-nowrap ${step === 3 ? 'text-primary' : 'text-muted-foreground'}`}>Confirm</div>
                    </div>
                </div>

                {/* Step 1: Upload */}
                {step === 1 && (
                    <div className="animate-in fade-in slide-in-from-right-2 duration-300">
                        <div className="flex items-center gap-2 text-[0.68rem] font-bold tracking-[0.08em] uppercase text-muted-foreground mb-2.5">
                            Upload a document to start this item
                            <div className="flex-1 h-[1px] bg-border" />
                        </div>

                        <div className="grid grid-cols-1 gap-2.5 mb-6">
                            <div className="bg-surface-2 border-2 border-primary bg-warn/10 rounded-[20px] p-[18px] px-3.5 flex flex-col items-center gap-2.5 text-center">
                                <div className="w-[46px] h-[46px] rounded-[13px] grid place-items-center bg-warn/10 text-warn">
                                    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><polyline points="14 2 14 8 20 8" /></svg>
                                </div>
                                <div className="text-[0.82rem] font-bold text-foreground">Upload Receipt</div>
                                <div className="text-[0.7rem] text-muted-foreground leading-[1.4]">Extract from PDF, JPG, or CSV</div>
                            </div>
                        </div>

                        <button
                            type="button"
                            className="w-full p-[14px] rounded-[16px] bg-primary text-primary-foreground font-extrabold text-[0.88rem] flex items-center justify-center gap-2 hover:opacity-90 transition-all cursor-pointer"
                            onClick={() => {
                                setStep(2);
                                window.scrollTo(0, 0);
                            }}
                        >
                            Continue →
                        </button>
                    </div>
                )}

                {/* Step 2: Details */}
                {step === 2 && (
                    <div className="animate-in fade-in slide-in-from-right-2 duration-300">

                        {/* Upload Zone – opens real upload modal */}
                        <div className="mb-5">
                            <div
                                role="button"
                                tabIndex={0}
                                onClick={() => onOpenUploadModal?.()}
                                onKeyDown={(e) => e.key === 'Enter' && onOpenUploadModal?.()}
                                className="border-[1.5px] border-dashed border-primary/30 rounded-[20px] p-7 px-5 text-center cursor-pointer transition-all bg-primary-muted hover:border-primary hover:bg-primary/[0.08]"
                            >
                                <div className="w-[48px] h-[48px] rounded-[13px] bg-primary/15 grid place-items-center text-primary mx-auto mb-3">
                                    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><polyline points="17 8 12 3 7 8" /><line x1="12" y1="3" x2="12" y2="15" /></svg>
                                </div>
                                <h4 className="text-[0.9rem] font-bold text-foreground mb-1">Drop your file here or tap to upload</h4>
                                <p className="text-[0.76rem] text-muted-foreground leading-[1.5]">PDF, JPG, PNG, or CSV. The backend will classify and extract data.</p>
                                <div className="flex gap-1.5 justify-center mt-3 flex-wrap">
                                    <span className="bg-surface-2 border border-border rounded-[6px] py-[3px] px-[9px] text-[0.67rem] font-bold text-soft">PDF</span>
                                    <span className="bg-surface-2 border border-border rounded-[6px] py-[3px] px-[9px] text-[0.67rem] font-bold text-soft">JPG</span>
                                    <span className="bg-surface-2 border border-border rounded-[6px] py-[3px] px-[9px] text-[0.67rem] font-bold text-soft">PNG</span>
                                    <span className="bg-surface-2 border border-border rounded-[6px] py-[3px] px-[9px] text-[0.67rem] font-bold text-soft">CSV</span>
                                </div>
                            </div>

                            {/* Simulated AI Result */}
                            <div className="bg-surface-3 border border-primary/20 rounded-[20px] p-4 mt-3">
                                <div className="flex items-center gap-2 mb-3">
                                    <div className="w-[28px] h-[28px] rounded-[8px] bg-primary/10 grid place-items-center text-primary">
                                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z" /></svg>
                                    </div>
                                    <span className="text-[0.82rem] font-bold text-foreground">AI extracted 6 fields</span>
                                    <span className="text-[0.71rem] text-muted-foreground ml-auto">Review below</span>
                                </div>
                                <div className="flex flex-col gap-[7px]">
                                    <div className="flex justify-between items-center"><span className="text-[0.73rem] text-muted-foreground">Brand</span><span className="text-[0.78rem] font-semibold text-foreground">Breville</span></div>
                                    <div className="flex justify-between items-center"><span className="text-[0.73rem] text-muted-foreground">Model</span><span className="text-[0.78rem] font-semibold text-foreground">BES870XL</span></div>
                                    <div className="flex justify-between items-center"><span className="text-[0.73rem] text-muted-foreground">Purchase date</span><span className="text-[0.78rem] font-semibold text-foreground">14 Jan 2023</span></div>
                                    <div className="flex justify-between items-center"><span className="text-[0.73rem] text-muted-foreground">Price paid</span><span className="text-[0.78rem] font-semibold text-foreground">₹24,500</span></div>
                                    <div className="flex justify-between items-center"><span className="text-[0.73rem] text-muted-foreground">Serial no.</span><span className="text-[0.78rem] font-semibold text-foreground">BRV-2301-4892</span></div>
                                    <div className="flex justify-between items-center"><span className="text-[0.73rem] text-muted-foreground">Warranty</span><span className="text-[0.78rem] font-semibold text-foreground">2 years · Jan 2025</span></div>
                                </div>
                            </div>
                        </div>

                        {/* Basic Info */}
                        <div className="mb-5">
                            <div className="flex items-center gap-2 text-[0.68rem] font-bold tracking-[0.08em] uppercase text-muted-foreground mb-2.5">
                                Basic information
                                <div className="flex-1 h-[1px] bg-border" />
                            </div>
                            <div className="mb-3">
                                <label className="block text-[0.73rem] font-bold text-soft mb-1.5">Item name <span className="text-primary ml-0.5">*</span></label>
                                <input type="text" placeholder="e.g. Breville Coffee Machine" defaultValue="Coffee Maker" className="w-full bg-surface-2 border border-border rounded-[10px] p-[11px] px-[13px] text-[0.86rem] text-foreground outline-none focus:border-primary transition-colors placeholder-muted-foreground" />
                            </div>
                            <div className="grid grid-cols-2 gap-2.5 mb-3">
                                <div>
                                    <label className="block text-[0.73rem] font-bold text-soft mb-1.5">Brand</label>
                                    <input type="text" placeholder="e.g. Breville" defaultValue="Breville" className="w-full bg-surface-2 border border-border rounded-[10px] p-[11px] px-[13px] text-[0.86rem] text-foreground outline-none focus:border-primary transition-colors placeholder-muted-foreground" />
                                </div>
                                <div>
                                    <label className="block text-[0.73rem] font-bold text-soft mb-1.5">Model</label>
                                    <input type="text" placeholder="e.g. BES870XL" defaultValue="BES870XL" className="w-full bg-surface-2 border border-border rounded-[10px] p-[11px] px-[13px] text-[0.86rem] text-foreground outline-none focus:border-primary transition-colors placeholder-muted-foreground" />
                                </div>
                            </div>
                            <div className="mb-3">
                                <label className="block text-[0.73rem] font-bold text-soft mb-1.5">Serial number</label>
                                <input type="text" placeholder="e.g. BRV-2301-4892" defaultValue="BRV-2301-4892" className="w-full bg-surface-2 border border-border rounded-[10px] p-[11px] px-[13px] text-[0.86rem] text-foreground outline-none focus:border-primary transition-colors placeholder-muted-foreground" />
                            </div>
                        </div>

                        {/* Location & Category */}
                        <div className="mb-5">
                            <div className="flex items-center gap-2 text-[0.68rem] font-bold tracking-[0.08em] uppercase text-muted-foreground mb-2.5">
                                Location &amp; category
                                <div className="flex-1 h-[1px] bg-border" />
                            </div>
                            <div className="grid grid-cols-2 gap-2.5 mb-3">
                                <div>
                                    <label className="block text-[0.73rem] font-bold text-soft mb-1.5">Room <span className="text-primary ml-0.5">*</span></label>
                                    <select className="w-full bg-surface-2 border border-border rounded-[10px] p-[11px] px-[13px] text-[0.86rem] text-foreground outline-none focus:border-primary transition-colors appearance-none pr-9">
                                        <option value="">Select room</option>
                                        <option>Kitchen</option>
                                        <option>Family Room</option>
                                        <option>Bedroom</option>
                                        <option>Bathroom</option>
                                        <option>Garage</option>
                                        <option>Other</option>
                                    </select>
                                </div>
                                <div>
                                    <label className="block text-[0.73rem] font-bold text-soft mb-1.5">Quantity</label>
                                    <input type="number" defaultValue="1" min="1" className="w-full bg-surface-2 border border-border rounded-[10px] p-[11px] px-[13px] text-[0.86rem] text-foreground outline-none focus:border-primary transition-colors" />
                                </div>
                            </div>

                            <div className="flex items-center gap-2 text-[0.68rem] font-bold tracking-[0.08em] uppercase text-muted-foreground mb-2.5 mt-3.5">
                                Category
                                <div className="flex-1 h-[1px] bg-border" />
                            </div>
                            <div className="grid grid-cols-3 gap-2">
                                {categories.map((cat) => (
                                    <div
                                        key={cat.name}
                                        onClick={() => setActiveCategory(cat.name)}
                                        className={`bg-surface-2 border rounded-[10px] p-2.5 px-2 text-center cursor-pointer transition-all ${activeCategory === cat.name ? 'border-primary bg-primary-muted' : 'border-border hover:border-primary/35'}`}
                                    >
                                        <div className="text-[1.2rem] mb-1">{cat.emoji}</div>
                                        <div className={`text-[0.7rem] font-semibold ${activeCategory === cat.name ? 'text-primary' : 'text-soft'}`}>{cat.name}</div>
                                    </div>
                                ))}
                            </div>
                        </div>

                        <div className="flex gap-2.5">
                            <button
                                type="button"
                                className="flex-1 p-[14px] px-0 rounded-[16px] bg-transparent border border-border text-soft font-bold text-[0.88rem] flex items-center justify-center gap-2 hover:border-primary hover:text-primary transition-colors cursor-pointer"
                                onClick={() => setStep(1)}
                            >
                                ← Back
                            </button>
                            <button
                                type="button"
                                className="flex-[2] p-[14px] rounded-[16px] bg-primary text-primary-foreground font-extrabold text-[0.88rem] flex items-center justify-center gap-2 hover:opacity-90 transition-all cursor-pointer"
                                onClick={() => setStep(3)}
                            >
                                Review &amp; Save →
                            </button>
                        </div>
                    </div>
                )}

                {/* Step 3: Confirm */}
                {step === 3 && (
                    <div className="animate-in fade-in slide-in-from-right-2 duration-300">
                        <div className="bg-surface-2 border border-border rounded-[20px] p-5 mb-3.5 relative">
                            <div className="flex items-start gap-[7px] mb-1">
                                <div className="w-[3px] h-[18px] bg-primary rounded-[2px] mt-[1px] shrink-0" />
                                <div className="text-[0.95rem] font-bold text-foreground">Review before saving</div>
                            </div>
                            <div className="text-[0.75rem] text-muted-foreground mb-4 pl-[10px]">
                                Confirm these details are correct.
                            </div>

                            <div className="flex items-center gap-3.5 mb-4 bg-surface-3 rounded-xl p-3.5">
                                <div className="w-[46px] h-[46px] rounded-xl bg-primary/10 border border-primary/20 grid place-items-center text-[1.3rem] shrink-0">☕</div>
                                <div>
                                    <div className="text-[1rem] font-extrabold text-foreground">Coffee Maker</div>
                                    <div className="text-[0.75rem] text-muted-foreground">Family Room · Appliance</div>
                                </div>
                                <span className="text-[0.67rem] font-bold tracking-[0.04em] px-[9px] py-[3px] rounded-full bg-warn/10 text-warn border border-warn/20 ml-auto">Partial</span>
                            </div>

                            <div className="flex flex-col gap-0">
                                <div className="flex justify-between items-center py-3.5 border-b border-border">
                                    <div>
                                        <div className="text-[0.71rem] font-bold tracking-[0.05em] uppercase text-muted-foreground mb-[3px]">Brand</div>
                                        <div className="text-[0.9rem] font-semibold text-foreground">Breville</div>
                                    </div>
                                    <button type="button" className="w-[28px] h-[28px] rounded-[7px] bg-surface-3 border border-border grid place-items-center text-muted-foreground hover:border-primary hover:text-primary transition-colors cursor-pointer" onClick={() => setStep(2)}>
                                        <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" /><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" /></svg>
                                    </button>
                                </div>
                                <div className="flex justify-between items-center py-3.5 border-b border-border">
                                    <div>
                                        <div className="text-[0.71rem] font-bold tracking-[0.05em] uppercase text-muted-foreground mb-[3px]">Model</div>
                                        <div className="text-[0.9rem] font-semibold text-foreground">BES870XL</div>
                                    </div>
                                    <button type="button" className="w-[28px] h-[28px] rounded-[7px] bg-surface-3 border border-border grid place-items-center text-muted-foreground hover:border-primary hover:text-primary transition-colors cursor-pointer" onClick={() => setStep(2)}>
                                        <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" /><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" /></svg>
                                    </button>
                                </div>
                                <div className="flex justify-between items-center py-3.5 border-b border-border">
                                    <div>
                                        <div className="text-[0.71rem] font-bold tracking-[0.05em] uppercase text-muted-foreground mb-[3px]">Serial</div>
                                        <div className="text-[0.9rem] font-semibold text-foreground">BRV-2301-4892</div>
                                    </div>
                                    <button type="button" className="w-[28px] h-[28px] rounded-[7px] bg-surface-3 border border-border grid place-items-center text-muted-foreground hover:border-primary hover:text-primary transition-colors cursor-pointer" onClick={() => setStep(2)}>
                                        <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" /><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" /></svg>
                                    </button>
                                </div>
                                <div className="flex justify-between items-center py-3.5 border-b border-border">
                                    <div>
                                        <div className="text-[0.71rem] font-bold tracking-[0.05em] uppercase text-muted-foreground mb-[3px]">Purchase date</div>
                                        <div className="text-[0.9rem] font-semibold text-foreground">14 Jan 2023</div>
                                    </div>
                                    <button type="button" className="w-[28px] h-[28px] rounded-[7px] bg-surface-3 border border-border grid place-items-center text-muted-foreground hover:border-primary hover:text-primary transition-colors cursor-pointer" onClick={() => setStep(2)}>
                                        <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" /><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" /></svg>
                                    </button>
                                </div>
                                <div className="flex justify-between items-center py-3.5 border-b border-border">
                                    <div>
                                        <div className="text-[0.71rem] font-bold tracking-[0.05em] uppercase text-muted-foreground mb-[3px]">Warranty</div>
                                        <div className="text-[0.9rem] font-normal italic text-muted-foreground">Not yet added</div>
                                    </div>
                                    <button type="button" className="w-[28px] h-[28px] rounded-[7px] bg-surface-3 border border-border grid place-items-center text-muted-foreground hover:border-primary hover:text-primary transition-colors cursor-pointer" onClick={() => setStep(2)}>
                                        <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" /><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" /></svg>
                                    </button>
                                </div>
                                <div className="flex justify-between items-center py-3.5">
                                    <div>
                                        <div className="text-[0.71rem] font-bold tracking-[0.05em] uppercase text-muted-foreground mb-[3px]">Insurance</div>
                                        <div className="text-[0.9rem] font-normal italic text-muted-foreground">Not yet added</div>
                                    </div>
                                    <button type="button" className="w-[28px] h-[28px] rounded-[7px] bg-surface-3 border border-border grid place-items-center text-muted-foreground hover:border-primary hover:text-primary transition-colors cursor-pointer" onClick={() => setStep(2)}>
                                        <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" /><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" /></svg>
                                    </button>
                                </div>
                            </div>
                        </div>

                        <div className="flex gap-2.5 items-start bg-warn/10 border border-warn/20 rounded-xl p-3 px-3.5 mb-3.5">
                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" className="shrink-0 mt-0.5 text-warn"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" /><line x1="12" y1="9" x2="12" y2="13" /><line x1="12" y1="17" x2="12.01" y2="17" /></svg>
                            <div className="text-[0.77rem] text-warn leading-[1.5]">
                                Warranty and insurance are missing. You can add them from the item detail page after saving.
                            </div>
                        </div>

                        <div className="flex gap-2.5">
                            <button
                                type="button"
                                className="flex-1 p-[14px] px-0 rounded-[16px] bg-transparent border border-border text-soft font-bold text-[0.88rem] flex items-center justify-center gap-2 hover:border-primary hover:text-primary transition-colors cursor-pointer"
                                onClick={() => setStep(2)}
                            >
                                ← Edit
                            </button>
                            <button
                                type="button"
                                className="flex-[2] p-[14px] rounded-[16px] bg-primary text-primary-foreground font-extrabold text-[0.88rem] flex items-center justify-center gap-2 hover:opacity-90 transition-all cursor-pointer"
                                onClick={onSave}
                            >
                                Save Item ✓
                            </button>
                        </div>
                    </div>
                )}

            </div>
        </div>
    );
}
