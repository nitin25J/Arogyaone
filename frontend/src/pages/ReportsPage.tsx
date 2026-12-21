import React, { useState } from 'react';
import { FileUp, ShieldAlert } from 'lucide-react';
import { PageHeader } from '../components/ui/PageHeader';
import { Badge } from '../components/ui/Badge';

export const ReportsPage: React.FC = () => {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  return (
    <div className="animate-page-in">
      <PageHeader
        eyebrow="DOCUMENT WORKSPACE"
        title="Medical reports"
        description="This frontend preview does not upload files, store documents, or run OCR."
        badge={<Badge tone="amber">Local Preview Only · No Backend</Badge>}
      />

      <div className="bg-white border border-[#e1e9ec] rounded-[13px] p-6 space-y-5">
        <label className="block border-2 border-dashed border-[#b8cbd0] rounded-[13px] p-10 text-center bg-[#f8fbfc] hover:border-[#10a6a3] transition cursor-pointer">
          <FileUp className="w-8 h-8 text-[#1673b9] mx-auto mb-2" />
          <h2 className="text-base font-bold text-[#17332d] m-0">
            Select a report file
          </h2>
          <p className="text-xs text-[#75858c] mt-1 mb-4">
            PDF or image file selection preview only. File contents are never
            uploaded, stored, or analysed.
          </p>
          <input
            type="file"
            accept=".pdf,image/*"
            onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
            className="text-xs text-[#4f6872] file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border file:border-[#dae5e8] file:bg-white file:text-xs file:font-bold file:text-[#172b3a] cursor-pointer"
          />
          <div className="mt-3 text-xs font-semibold text-[#4f6872]">
            {selectedFile
              ? `Selected: ${selectedFile.name} (${Math.round(
                  selectedFile.size / 1024,
                )} KB) · not uploaded`
              : 'No file selected'}
          </div>
        </label>

        <div className="bg-[#f5f8fa] border border-[#e1e9ec] rounded-xl p-4 flex items-start gap-3 text-xs text-[#4f6872]">
          <ShieldAlert className="w-4 h-4 text-[#1673b9] shrink-0 mt-0.5" />
          <div>
            <b className="text-[#172b3a]">Privacy note:</b> Do not select real
            medical records. Document upload and OCR processing are not
            implemented in the backend API.
          </div>
        </div>
      </div>
    </div>
  );
};
