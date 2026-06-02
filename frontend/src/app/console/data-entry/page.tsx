"use client";

import React, { useState, useMemo, useEffect } from "react";
import {
  Search,
  CheckCircle,
  AlertTriangle,
  Calculator,
  ArrowRight,
  Info,
  Shield,
  Zap,
  Clock,
  Send,
  Cpu,
  User,
  ChevronDown,
  FileText,
  Factory,
  Layers,
  Save,
  CheckSquare
} from "lucide-react";

/**
 * B2B PCF Data Entry Page (Layout Refactored with Step Indicator)
 * Persona: Alpha Metal (Tier-2 Supplier)
 */
export default function DataEntryPage() {
  // --- [STATES] ---
  
  // 01. 소재 정보 및 정규화
  const [isAiEnabled, setIsAiEnabled] = useState(true);
  const [material, setMaterial] = useState("");
  const [manualDetail, setManualDetail] = useState("");
  const [isAiValidated, setIsAiValidated] = useState(false);
  const [showAiDropdown, setShowAiDropdown] = useState(false);

  // 1.5 활동 자료 및 EPD
  const [isEpdMode, setIsEpdMode] = useState(false);
  const [plantName, setPlantName] = useState("");
  const [facilityName, setFacilityName] = useState("");
  const [energyType, setEnergyType] = useState("Power");
  const [energyUsage, setEnergyUsage] = useState("");
  const [energyUnit, setEnergyUnit] = useState("MWh");

  // 02. 할당 방식 및 위저드
  const [allocationMethod, setAllocationMethod] = useState<"physical" | "sales" | "bom">("physical");
  const [isTimeEnabled, setIsTimeEnabled] = useState(false);
  const [physicalData, setPhysicalData] = useState({
    targetProduction: "",
    plantOperation: "",
    residenceTime: ""
  });
  const [bomData, setBomData] = useState({
    materialName: "",
    ratio: ""
  });

  // 하단 결재 및 제출
  const [isInternalApproved, setIsInternalApproved] = useState(false);
  const [isFinalConfirmed, setIsFinalConfirmed] = useState(false);

  // --- [LOGIC] ---

  // AI Suggestion Logic (Section 01)
  const aiSuggestion = useMemo(() => {
    if (!isAiEnabled || isAiValidated || material.length < 2) return null;
    const lowerMaterial = material.toLowerCase();
    if (lowerMaterial.includes("알미늄") || lowerMaterial.includes("알루미늄")) return "Aluminum Sheet";
    if (lowerMaterial.includes("철강") || lowerMaterial.includes("철판")) return "Steel Frame";
    return null;
  }, [material, isAiEnabled, isAiValidated]);

  useEffect(() => {
    if (aiSuggestion) setShowAiDropdown(true);
    else setShowAiDropdown(false);
  }, [aiSuggestion]);

  const handleApplyAiFix = (suggested: string) => {
    setMaterial(suggested);
    setIsAiValidated(true);
    setShowAiDropdown(false);
  };

  const isRuleViolation = allocationMethod === "sales";
  const isSubmitDisabled = !isInternalApproved || !isFinalConfirmed || !material;

  // Step Highlight Logic (Simulated for Prototype)
  const currentStep = 1; // 1: Info, 2: Activity, 3: Wizard, 4: Submit

  return (
    <div className="p-6 md:p-10 max-w-[1400px] mx-auto min-h-screen font-sans bg-[#f8fafc] text-slate-900">
      {/* Header Area */}
      <header className="mb-12 flex flex-col md:flex-row md:items-end justify-between gap-6">
        <div>
          <div className="flex items-center gap-2 mb-2">
            <span className="bg-blue-50 text-blue-700 text-[11px] font-bold px-2 py-0.5 rounded-full border border-blue-100 uppercase tracking-wider">
              Tier-2 Supplier
            </span>
            <span className="text-slate-400 text-xs">REG-2024-ALPHAMETAL</span>
          </div>
          <h1 className="text-2xl font-black tracking-tight text-slate-900">
            공급망 PCF 데이터 입력 시스템
          </h1>
          <p className="text-slate-500 text-sm mt-1">
            알파메탈(Alpha Metal) 산정 담당자 전용 워크스페이스
          </p>
        </div>
      </header>

      {/* Main Content Area with 2-Column Layout */}
      <div className="flex gap-12 lg:gap-20 items-start mb-24">
        
        {/* LEFT: Sticky Step Indicator (Fixed Sidebar) */}
        <aside className="hidden xl:block w-[240px] sticky top-12 pt-4">
          <nav className="relative">
            {/* Vertical Line */}
            <div className="absolute left-[7px] top-2 bottom-2 w-px bg-slate-200"></div>
            
            <ul className="space-y-10 relative">
              {[
                { id: 1, label: "소재 정보 및 정규화" },
                { id: 2, label: "활동 자료 (Activity Data)" },
                { id: 3, label: "할당 위저드" },
                { id: 4, label: "결재 및 최종 제출" }
              ].map((step) => (
                <li key={step.id} className="flex items-start gap-6 group">
                  <div className={`w-3.5 h-3.5 rounded-full z-10 mt-1.5 transition-all duration-300 ${
                    currentStep === step.id 
                      ? "bg-slate-900 ring-4 ring-slate-100 scale-110" 
                      : currentStep > step.id ? "bg-blue-600" : "bg-slate-200"
                  }`} />
                  <div className="flex flex-col">
                    <span className={`text-[10px] font-bold uppercase tracking-widest mb-1 ${
                      currentStep === step.id ? "text-blue-600" : "text-slate-400"
                    }`}>
                      Step 0{step.id}
                    </span>
                    <span className={`text-sm transition-colors duration-300 ${
                      currentStep === step.id 
                        ? "text-slate-900 font-bold" 
                        : "text-slate-400 font-medium"
                    }`}>
                      {step.label}
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          </nav>
        </aside>

        {/* RIGHT: Input Form + Summary (Existing Content) */}
        <main className="flex-1 min-w-0">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
            {/* Form Column */}
            <div className="lg:col-span-8 space-y-10">
              
              {/* Section 01: 소재 정보 및 AI 정규화 */}
              <div className="bg-white border border-slate-200 rounded-2xl p-8 relative overflow-visible shadow-sm hover:shadow-md transition-shadow">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-8">
                  <div className="flex items-center gap-3">
                    <div className="p-2.5 bg-indigo-50 text-indigo-600 rounded-xl">
                      <Shield size={22} />
                    </div>
                    <div>
                      <h2 className="text-lg font-bold text-slate-900 leading-none">01. 소재 정보 및 정규화</h2>
                      <p className="text-xs text-slate-400 mt-1.5 font-medium tracking-tight text-balance">글로벌 표준 소재 명칭으로 자동 변환합니다.</p>
                    </div>
                  </div>
                  
                  <div className="flex items-center gap-1 p-1 bg-slate-100 rounded-xl border border-slate-200 self-start md:self-auto">
                    <button
                      onClick={() => setIsAiEnabled(true)}
                      className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-[10px] font-black transition-all ${
                        isAiEnabled ? "bg-white text-indigo-600 shadow-sm" : "text-slate-500 hover:text-slate-700"
                      }`}
                    >
                      <Cpu size={12} /> AI 사용
                    </button>
                    <button
                      onClick={() => {
                        setIsAiEnabled(false);
                        setIsAiValidated(false);
                      }}
                      className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-[10px] font-black transition-all ${
                        !isAiEnabled ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-700"
                      }`}
                    >
                      <User size={12} /> 직접 입력(미사용)
                    </button>
                  </div>
                </div>

                <div className="space-y-6">
                  <div className="relative">
                    <div className="flex items-center justify-between mb-2">
                      <label className="block text-sm font-bold text-slate-700 flex items-center gap-1">
                        투입 소재명 <span className="text-red-500">*</span>
                      </label>
                      {isAiValidated && (
                        <div className="flex items-center gap-1 text-emerald-600 text-[10px] font-bold animate-in fade-in">
                          <CheckCircle size={10} /> AI 매핑 완료
                        </div>
                      )}
                    </div>
                    <div className="relative">
                      <input
                        type="text"
                        placeholder={isAiEnabled ? "예: 알미늄, 철강 등..." : "소재명을 정확히 입력하세요."}
                        value={material}
                        onChange={(e) => {
                          setMaterial(e.target.value);
                          if (isAiValidated) setIsAiValidated(false);
                        }}
                        className={`w-full px-4 py-3 bg-slate-50 border rounded-xl text-sm transition-all focus:outline-none focus:ring-4 focus:ring-blue-500/10 focus:bg-white ${
                          isAiValidated ? "border-emerald-200" : "border-slate-200"
                        }`}
                      />
                      <div className="absolute right-4 top-1/2 -translate-y-1/2 text-slate-300">
                        <Search size={18} />
                      </div>
                    </div>

                    {isAiEnabled && showAiDropdown && aiSuggestion && (
                      <div className="absolute top-[calc(100%+10px)] left-0 right-0 z-50 animate-in fade-in slide-in-from-top-2 duration-200">
                        <button
                          onClick={() => handleApplyAiFix(aiSuggestion)}
                          className="w-full text-left bg-slate-900 text-white p-4 rounded-2xl shadow-2xl border border-slate-800 group hover:scale-[1.01] transition-transform"
                        >
                          <div className="flex items-center justify-between">
                            <div className="flex items-center gap-3">
                              <div className="p-2 bg-blue-600 rounded-lg group-hover:bg-blue-500 transition-colors">
                                <Cpu size={16} className="text-white" />
                              </div>
                              <div>
                                <p className="text-[10px] font-black text-blue-400 uppercase tracking-widest mb-0.5">AI Normalization Suggestion</p>
                                <p className="text-sm">
                                  "{material}" → <span className="text-blue-300 font-bold underline underline-offset-4">{aiSuggestion}</span>
                                </p>
                              </div>
                            </div>
                            <ArrowRight size={18} className="text-slate-500 group-hover:translate-x-1 transition-transform" />
                          </div>
                        </button>
                      </div>
                    )}
                  </div>

                  {!isAiEnabled && (
                    <div className="pt-6 border-t border-slate-100 animate-in slide-in-from-top-4">
                      <label className="block text-sm font-bold text-slate-700 mb-2">
                        철강 세부 정보 (직접 입력)
                      </label>
                      <input
                        type="text"
                        placeholder="규격, 제조사 등 추가 상세 정보를 입력하세요."
                        value={manualDetail}
                        onChange={(e) => setManualDetail(e.target.value)}
                        className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-4 focus:ring-blue-500/10 focus:bg-white"
                      />
                    </div>
                  )}
                </div>
              </div>

              {/* Section 1.5: 활동 자료 및 EPD */}
              <div className="bg-white border border-slate-200 rounded-2xl p-8 shadow-sm hover:shadow-md transition-shadow">
                <div className="flex items-center justify-between mb-8">
                  <div className="flex items-center gap-3">
                    <div className="p-2.5 bg-amber-50 text-amber-600 rounded-xl">
                      <FileText size={22} />
                    </div>
                    <div>
                      <h2 className="text-lg font-bold text-slate-900 leading-none">1.5 활동 자료 및 EPD</h2>
                      <p className="text-xs text-slate-400 mt-1.5 font-medium tracking-tight">인증서가 있는 경우 EPD 모드를 활성화하세요.</p>
                    </div>
                  </div>

                  <label className="relative inline-flex items-center cursor-pointer">
                    <input 
                      type="checkbox" 
                      className="sr-only peer" 
                      checked={isEpdMode}
                      onChange={() => setIsEpdMode(!isEpdMode)}
                    />
                    <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
                    <span className="ml-3 text-[11px] font-black text-slate-700 uppercase tracking-widest">EPD Mode</span>
                  </label>
                </div>

                {isEpdMode ? (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-6 animate-in fade-in duration-300">
                    <div className="space-y-2">
                      <label className="block text-xs font-black text-slate-400 uppercase tracking-widest">PDF 인증서 업로드</label>
                      <input 
                        type="file" 
                        className="w-full text-xs text-slate-500 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-xs file:font-black file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100 cursor-pointer border border-slate-200 p-2 rounded-xl"
                      />
                    </div>
                    <div className="space-y-2">
                      <label className="block text-xs font-black text-slate-400 uppercase tracking-widest">EPD 배출계수 (kgCO2/unit)</label>
                      <input 
                        type="number" 
                        placeholder="0.0000"
                        className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:bg-white focus:ring-4 focus:ring-blue-500/10 outline-none"
                      />
                    </div>
                  </div>
                ) : (
                  <div className="space-y-6 animate-in fade-in duration-300">
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                      <div className="space-y-2">
                        <label className="block text-xs font-black text-slate-400 uppercase tracking-widest flex items-center gap-1">
                          <Factory size={12} /> 생산 공장명
                        </label>
                        <input 
                          type="text" 
                          placeholder="알파메탈 인천 1공장"
                          value={plantName}
                          onChange={(e) => setPlantName(e.target.value)}
                          className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:bg-white outline-none"
                        />
                      </div>
                      <div className="space-y-2">
                        <label className="block text-xs font-black text-slate-400 uppercase tracking-widest">생산 설비명 (자체 시설명)</label>
                        <input 
                          type="text" 
                          placeholder="압출기 #4 (Extruder-04)"
                          value={facilityName}
                          onChange={(e) => setFacilityName(e.target.value)}
                          className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:bg-white outline-none"
                        />
                      </div>
                    </div>

                    <div className="pt-4 border-t border-slate-100">
                      <label className="block text-[11px] font-black text-slate-400 uppercase tracking-widest mb-3">에너지 사용 정보</label>
                      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                        <select 
                          value={energyType}
                          onChange={(e) => setEnergyType(e.target.value)}
                          className="px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-sm outline-none focus:bg-white appearance-none cursor-pointer"
                        >
                          <option>Power (전력)</option>
                          <option>LNG (액화천연가스)</option>
                          <option>Diesel (경유)</option>
                        </select>
                        <input 
                          type="number" 
                          placeholder="사용량 입력"
                          value={energyUsage}
                          onChange={(e) => setEnergyUsage(e.target.value)}
                          className="px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-sm outline-none focus:bg-white"
                        />
                        <select 
                          value={energyUnit}
                          onChange={(e) => setEnergyUnit(e.target.value)}
                          className="px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-sm outline-none focus:bg-white appearance-none cursor-pointer"
                        >
                          <option>MWh</option>
                          <option>kWh</option>
                          <option>ton</option>
                          <option>Nm3</option>
                        </select>
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {/* Section 02: 할당 방식 및 연산 위저드 */}
              <div className="bg-white border border-slate-200 rounded-2xl p-8 shadow-sm hover:shadow-md transition-shadow">
                <div className="flex items-center gap-3 mb-8">
                  <div className="p-2.5 bg-slate-900 text-white rounded-xl">
                    <Calculator size={22} />
                  </div>
                  <div>
                    <h2 className="text-lg font-bold text-slate-900 leading-none">02. 할당 방식 선택 및 연산</h2>
                    <p className="text-xs text-slate-400 mt-1.5 font-medium tracking-tight">산정 기준(ISO 14067)에 부합하는 할당 방식을 선택하세요.</p>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
                  <button
                    onClick={() => setAllocationMethod("physical")}
                    className={`p-4 rounded-2xl border-2 text-left transition-all ${
                      allocationMethod === "physical"
                        ? "border-blue-600 bg-blue-50/50"
                        : "border-slate-100 bg-slate-50 hover:border-slate-200"
                    }`}
                  >
                    <div className="flex justify-between items-center mb-1">
                      <span className={`font-bold text-[11px] uppercase tracking-wider ${allocationMethod === "physical" ? "text-blue-700" : "text-slate-600"}`}>
                        물리적 할당
                      </span>
                      {allocationMethod === "physical" && <div className="w-1.5 h-1.5 bg-blue-600 rounded-full" />}
                    </div>
                    <p className="text-[10px] text-slate-400 font-medium tracking-tight">생산량/시간 기반</p>
                  </button>

                  <button
                    onClick={() => setAllocationMethod("sales")}
                    className={`p-4 rounded-2xl border-2 text-left transition-all ${
                      allocationMethod === "sales"
                        ? "border-red-500 bg-red-50/50"
                        : "border-slate-100 bg-slate-50 hover:border-slate-200"
                    }`}
                  >
                    <div className="flex justify-between items-center mb-1">
                      <span className={`font-bold text-[11px] uppercase tracking-wider ${allocationMethod === "sales" ? "text-red-700" : "text-slate-600"}`}>
                        매출 비중 할당
                      </span>
                      {allocationMethod === "sales" && <div className="w-1.5 h-1.5 bg-red-600 rounded-full" />}
                    </div>
                    <p className="text-[10px] text-slate-400 font-medium tracking-tight">ISO 기준 확인 필요</p>
                  </button>

                  <button
                    onClick={() => setAllocationMethod("bom")}
                    className={`p-4 rounded-2xl border-2 text-left transition-all ${
                      allocationMethod === "bom"
                        ? "border-emerald-600 bg-emerald-50/50"
                        : "border-slate-100 bg-slate-50 hover:border-slate-200"
                    }`}
                  >
                    <div className="flex justify-between items-center mb-1">
                      <span className={`font-bold text-[11px] uppercase tracking-wider ${allocationMethod === "bom" ? "text-emerald-700" : "text-slate-600"}`}>
                        BOM 롤업
                      </span>
                      {allocationMethod === "bom" && <div className="w-1.5 h-1.5 bg-emerald-600 rounded-full" />}
                    </div>
                    <p className="text-[10px] text-slate-400 font-medium tracking-tight">재료 비율 기반 롤업</p>
                  </button>
                </div>

                {isRuleViolation && (
                  <div className="mb-8 p-4 bg-red-50 border border-red-100 rounded-xl flex gap-3 animate-in shake duration-500">
                    <AlertTriangle className="text-red-500 shrink-0" size={18} />
                    <div className="text-xs text-red-700 font-medium">
                      <strong className="block mb-0.5 text-red-900 font-black">ISO 14067 산정 기준 위배</strong>
                      본 공정은 전력 사용량이 주된 탄소 배출원이므로 매출 비중 할당이 불가합니다. 물리적 할당을 선택하십시오.
                    </div>
                  </div>
                )}

                {allocationMethod === "physical" && (
                  <div className="pt-6 border-t border-slate-100 space-y-6 animate-in slide-in-from-bottom-4">
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                      <div className="space-y-2">
                        <label className="block text-[11px] font-black text-slate-400 uppercase tracking-widest">타겟 제품 생산량 (ton)</label>
                        <input 
                          type="number" 
                          placeholder="0.00"
                          className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-sm outline-none focus:bg-white"
                        />
                      </div>
                      <div className="space-y-2">
                        <label className="block text-[11px] font-black text-slate-400 uppercase tracking-widest">공장 전체 가동치</label>
                        <input 
                          type="number" 
                          placeholder="0.00"
                          className="w-full px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl text-sm outline-none focus:bg-white"
                        />
                      </div>
                    </div>

                    <div className="p-6 bg-slate-50 border border-slate-100 rounded-2xl transition-all hover:bg-slate-100/50">
                      <div className="flex items-center justify-between mb-4">
                        <div className="flex items-center gap-2">
                          <Clock size={16} className="text-slate-400" />
                          <label className="text-sm font-bold text-slate-700 tracking-tight">공정 체류 시간 반영</label>
                        </div>
                        <label className="relative inline-flex items-center cursor-pointer scale-75 origin-right">
                          <input 
                            type="checkbox" 
                            className="sr-only peer" 
                            checked={isTimeEnabled}
                            onChange={() => setIsTimeEnabled(!isTimeEnabled)}
                          />
                          <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-indigo-600"></div>
                        </label>
                      </div>
                      
                      {isTimeEnabled && (
                        <div className="animate-in slide-in-from-top-2 duration-200">
                          <input 
                            type="number" 
                            placeholder="체류 시간 입력 (Hour)"
                            className="w-full px-4 py-3 bg-white border border-indigo-100 rounded-xl text-sm shadow-sm outline-none focus:ring-4 focus:ring-indigo-500/10"
                          />
                          <p className="text-[10px] text-indigo-500 mt-2 flex items-center gap-1 font-bold italic">
                            <Info size={10} /> 가동률(Utilisation) 연산에 체류 시간이 가중치로 반영됩니다.
                          </p>
                        </div>
                      )}
                    </div>
                  </div>
                )}

                {allocationMethod === "bom" && (
                  <div className="pt-6 border-t border-slate-100 space-y-4 animate-in slide-in-from-bottom-4">
                    <div className="grid grid-cols-2 md:grid-cols-12 gap-4">
                      <div className="md:col-span-8">
                        <label className="block text-[11px] font-black text-slate-400 uppercase tracking-widest mb-1">원자재명</label>
                        <input 
                          type="text" 
                          placeholder="Raw Material A"
                          className="w-full px-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm outline-none focus:bg-white"
                        />
                      </div>
                      <div className="md:col-span-4">
                        <label className="block text-[11px] font-black text-slate-400 uppercase tracking-widest mb-1">비율 (%)</label>
                        <input 
                          type="number" 
                          placeholder="0%"
                          className="w-full px-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm outline-none focus:bg-white"
                        />
                      </div>
                    </div>
                    <button className="text-xs font-black text-emerald-600 hover:text-emerald-700 flex items-center gap-1 transition-colors">
                      + 재료 추가하기 (Add Material)
                    </button>
                  </div>
                )}
              </div>
            </div>

            {/* RIGHT SIDEBAR: Summary Sidebar (Fixed width in Grid) */}
            <div className="lg:col-span-4 sticky top-12 space-y-6">
              <div className="bg-white border border-slate-200 rounded-[32px] p-8 shadow-sm hover:shadow-md transition-shadow">
                <h3 className="text-lg font-bold mb-8 flex items-center gap-2 tracking-tight">
                  <Layers size={18} className="text-blue-600" /> 산정 요약 실시간 뷰
                </h3>
                <div className="space-y-4 text-sm font-medium">
                  <div className="flex justify-between items-center py-2.5 border-b border-slate-50">
                    <span className="text-slate-400 text-xs font-bold uppercase tracking-wider">데이터 모드</span>
                    <span className="text-slate-900">{isEpdMode ? "EPD 인증서" : "활동 자료"}</span>
                  </div>
                  <div className="flex justify-between items-center py-2.5 border-b border-slate-50">
                    <span className="text-slate-400 text-xs font-bold uppercase tracking-wider">대상 소재</span>
                    <span className="text-slate-900">{material || "-"}</span>
                  </div>
                  <div className="flex justify-between items-center py-2.5 border-b border-slate-50">
                    <span className="text-slate-400 text-xs font-bold uppercase tracking-wider">할당 방식</span>
                    <span className={`font-black ${isRuleViolation ? "text-red-500" : "text-blue-600"}`}>
                      {allocationMethod === "physical" ? "물리적" : allocationMethod === "sales" ? "매출(위배)" : "BOM 롤업"}
                    </span>
                  </div>
                  <div className="pt-6 mt-4">
                    <div className="bg-slate-900 rounded-[24px] p-6 shadow-xl shadow-slate-200">
                      <p className="text-[10px] text-slate-400 font-black uppercase mb-1 tracking-[0.2em]">Estimated PCF</p>
                      <p className="text-3xl font-black text-white leading-tight tracking-tighter">0.000 <span className="text-xs font-normal text-slate-500 tracking-normal">kgCO2e/kg</span></p>
                    </div>
                  </div>
                </div>
              </div>

              <div className="bg-indigo-50/50 border border-indigo-100 p-6 rounded-[24px] flex gap-4 transition-all hover:bg-indigo-50">
                <Info className="text-indigo-600 shrink-0" size={20} />
                <p className="text-[11px] text-indigo-900 leading-relaxed font-bold tracking-tight">
                  <strong>전문가 가이드:</strong><br/>
                  BOM 롤업 방식은 정밀도가 높으나 하위 부품의 PCF가 모두 확보되어야 합니다. 데이터가 부족할 경우 물리적 할당을 권장합니다.
                </p>
              </div>
            </div>
          </div>
        </main>
      </div>

      {/* --- BOTTOM SUBMISSION FLOW (FIXED) --- */}
      <div className="fixed bottom-0 left-0 right-0 bg-white/80 backdrop-blur-2xl border-t border-slate-200 z-[100] p-6 shadow-[0_-15px_50px_rgba(0,0,0,0.06)]">
        <div className="max-w-[1400px] mx-auto flex flex-col md:flex-row items-center justify-between gap-6 px-4">
          {/* Left: Save Draft */}
          <button className="flex items-center gap-2 px-8 py-3.5 border border-slate-200 rounded-2xl text-slate-600 text-sm font-black hover:bg-slate-50 hover:text-slate-900 transition-all active:scale-95">
            <Save size={16} /> Draft Save
          </button>

          {/* Right: Checkboxes and Final Submit */}
          <div className="flex flex-col md:flex-row items-center gap-10">
            <div className="flex flex-col gap-2.5">
              <label className="flex items-center gap-3 cursor-pointer group">
                <div className="relative">
                  <input 
                    type="checkbox" 
                    className="sr-only peer" 
                    checked={isInternalApproved}
                    onChange={() => setIsInternalApproved(!isInternalApproved)}
                  />
                  <div className="w-5 h-5 border-2 border-slate-300 rounded-lg peer-checked:bg-blue-600 peer-checked:border-blue-600 transition-all"></div>
                  <CheckSquare size={14} className="absolute top-0.5 left-0.5 text-white opacity-0 peer-checked:opacity-100 transition-all" />
                </div>
                <span className="text-[11px] font-black text-slate-500 uppercase tracking-widest group-hover:text-slate-900 transition-colors">Internal Approval</span>
              </label>
              <label className="flex items-center gap-3 cursor-pointer group">
                <div className="relative">
                  <input 
                    type="checkbox" 
                    className="sr-only peer" 
                    checked={isFinalConfirmed}
                    onChange={() => setIsFinalConfirmed(!isFinalConfirmed)}
                  />
                  <div className="w-5 h-5 border-2 border-slate-300 rounded-lg peer-checked:bg-blue-600 peer-checked:border-blue-600 transition-all"></div>
                  <CheckSquare size={14} className="absolute top-0.5 left-0.5 text-white opacity-0 peer-checked:opacity-100 transition-all" />
                </div>
                <span className="text-[11px] font-black text-slate-500 uppercase tracking-widest group-hover:text-slate-900 transition-colors">Final Data Confirm</span>
              </label>
            </div>

            <button
              disabled={isSubmitDisabled}
              className={`flex items-center gap-3 px-12 py-4 rounded-[20px] font-black text-sm uppercase tracking-widest transition-all ${
                isSubmitDisabled
                  ? "bg-slate-100 text-slate-400 cursor-not-allowed"
                  : "bg-slate-900 text-white shadow-[0_15px_40px_rgba(0,0,0,0.1)] hover:bg-blue-600 hover:shadow-blue-200 active:scale-[0.97]"
              }`}
            >
              Submit to LG ES <Send size={18} />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
