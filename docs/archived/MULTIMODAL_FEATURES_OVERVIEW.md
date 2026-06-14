# Multimodal Chat Features - Visual Overview

## 🎯 Three Main Input Methods

### 1. 📎 **File Upload Button**
```
Click button → File picker opens → Select file(s) → Preview shows
├── Supported: PDF, JPG, PNG, GIF, WebP, TXT, CSV
├── Size limits: 10MB images, 50MB documents
├── Max: 5 files per message
└── Features: Drag thumbnails, remove individual files
```

**UI Example:**
```
┌─────────────────────────────────────────┐
│ [📎] [📷] [🎤] ┌──────────────────┐ [➤] │
│                │ Ask me anything  │     │
└─────────────────────────────────────────┘
     ↓ (After clicking 📎)
┌─────────────────────────────────────────┐
│ [📋] document.pdf    │ [X]               │
│ [🖼️] photo.jpg       │ [X]               │
│ 5.2MB ↑ 2.3MB ↑                         │
└─────────────────────────────────────────┘
```

---

### 2. 📷 **Camera Button**
```
Click button → Camera opens → Take photo → Preview shows
├── Works on mobile & desktop
├── Uses device camera
├── Automatic format conversion
└── Instant integration to chat
```

**Mobile Experience:**
```
┌─────────────────────┐
│     Camera View     │  ← Full screen
│                     │
│  [📸] Capture       │  ← Button at bottom
└─────────────────────┘
       ↓
┌─────────────────────┐
│  Photo Preview      │  ← Shows in chat
│  [X]                │  ← Can remove
└─────────────────────┘
```

---

### 3. 🎤 **Microphone Button**
```
Click button → Recorder opens → Record audio → Playback shows
├── Record button: 🔴 red (active)
├── Pause button: ⏸️  (during recording)
├── Resume button: ▶️  (if paused)
├── Send button: ✓ (finish recording)
└── Cancel button: ✕ (discard)
```

**Recording Interface:**
```
┌────────────────────────────────────────┐
│ 🔴 Recording...     [00:15]             │
│ ┌──────────────────────────────────────┐│
│ │ [⏸] [✓] [✕] [Dismiss]               ││
│ └──────────────────────────────────────┘│
└────────────────────────────────────────┘
       ↓ (After recording)
┌────────────────────────────────────────┐
│ [▶️] recording-123.webm    [⬇️]          │
│ ▓▓▓▓▓░░░░░  00:15 / 00:45               │
└────────────────────────────────────────┘
```

---

## 📊 Message Structure

### Text Only (Original)
```
┌─────────────────────────────────────────┐
│                User Says:               │
│ "Why did NIFTY rally today?"           │
└─────────────────────────────────────────┘
       ↓ (API Call)
┌─────────────────────────────────────────┐
│              AI Responds:                │
│ NIFTY rallied 1.5% due to...           │
│ • Foreign inflows: $200M                │
│ • IT sector strength                    │
│ • Positive market sentiment             │
└─────────────────────────────────────────┘
```

### Multimodal (New)
```
┌─────────────────────────────────────────┐
│              User Sends:                 │
│ [📊 chart.png] "Is this a setup?"      │
│  ┌──────────────────────────────────┐   │
│  │         Chart Preview            │   │
│  │     [100 - RELIANCE chart]       │   │
│  └──────────────────────────────────┘   │
└─────────────────────────────────────────┘
       ↓ (Vision API Analysis)
┌─────────────────────────────────────────┐
│              AI Responds:                │
│ Looking at your chart:                  │
│ • Price at 2650, above 20-day MA        │
│ • RSI shows 65 (slightly overbought)    │
│ • Good volume on last 3 days            │
│ This could be a valid setup...          │
└─────────────────────────────────────────┘
```

---

## 🎨 UI Components Layout

### Input Bar (Bottom)
```
┌─────────────────────────────────────────────────┐
│ [📎 Files] [📷 Camera] [🎤 Audio]              │
│ ┌──────────────────────────────────┐  [Send] │
│ │ Ask me anything about markets... │  [  ➤  ] │
│ └──────────────────────────────────┘          │
│                                                 │
│ [When files added, shows preview grid:]        │
│ ┌──────┐  ┌──────┐  ┌──────┐                   │
│ │ PDF  │  │ IMG  │  │ DOC  │                   │
│ │ [X]  │  │ [X]  │  │ [X]  │                   │
│ │ 2.1MB│  │85%   │  │ 1.4MB│                   │
│ └──────┘  └──────┘  └──────┘                   │
└─────────────────────────────────────────────────┘
```

### Message Area (Center)
```
┌─────────────────────────────────────────────────┐
│                   Chat Messages                  │
│                                                 │
│  👤                                             │
│  ┌───────────────────┐                          │
│  │ Hello! I'm ready! │                          │
│  └───────────────────┘                          │
│                                                 │
│                              🤖                  │
│                    ┌──────────────────────┐     │
│                    │ Ask me anything      │     │
│                    │ about markets...     │     │
│                    └──────────────────────┘     │
│                                                 │
│  👤                                             │
│  ┌────────────────────────────┐                 │
│  │ [📊 chart.png]             │                 │
│  │ "Is this a valid setup?"   │                 │
│  │ ┌──────────────────────┐   │                 │
│  │ │    Chart Preview     │ X │                 │
│  │ │ (00:45 uploading)    │   │                 │
│  │ └──────────────────────┘   │                 │
│  └────────────────────────────┘                 │
│                                                 │
└─────────────────────────────────────────────────┘
```

---

## 🔄 Message Types Supported

### 1️⃣ Text Only
```javascript
{
  type: "user",
  content: "What is RSI?",
  attachments: undefined
}
```

### 2️⃣ With Image
```javascript
{
  type: "user",
  content: "Analyze this chart",
  attachments: [
    {
      type: "image",
      fileName: "chart.png",
      thumbnail: "data:image/png...",
      fileSize: 245000
    }
  ]
}
```

### 3️⃣ With Audio
```javascript
{
  type: "user",
  content: "What do you think about this?",
  attachments: [
    {
      type: "audio",
      fileName: "recording.webm",
      duration: 45,
      url: "blob:http://localhost/...",
      fileSize: 145000
    }
  ]
}
```

### 4️⃣ With Multiple Files
```javascript
{
  type: "user",
  content: "Please review these documents",
  attachments: [
    { type: "image", fileName: "screenshot.png", ... },
    { type: "file", fileName: "data.pdf", ... },
    { type: "file", fileName: "notes.txt", ... }
  ]
}
```

---

## 🎯 User Interactions

### Scenario 1: Upload & Analyze Chart
```
1. User clicks [📎]
2. File picker opens
3. User selects chart.png
4. Image preview appears
5. User types "Is this a valid entry?"
6. User clicks [Send]
7. Vision API analyzes image
8. AI responds with analysis
9. Chat continues normally
```

### Scenario 2: Voice Message
```
1. User clicks [🎤]
2. Recorder UI appears
3. User clicks [🔴]
4. User speaks for 20 seconds
5. User clicks [✓] to finish
6. Audio preview appears with playback
7. User types "Does this sound good?"
8. User clicks [Send]
9. AI responds to both audio context and text
```

### Scenario 3: Take Photo + Question
```
1. User clicks [📷]
2. Camera opens
3. User captures photo
4. Preview shows immediately
5. User types "What stock is this?"
6. User clicks [Send]
7. Vision AI identifies content
8. AI provides market context
```

---

## ✨ Key UI Features

### Progress Indicators
```
File uploading:        [████░░░░░] 40%
Recording in progress: [●●●●○○○○○] 00:15
Playback:             [●●●●●○○○○] 00:22 / 00:45
```

### Visual Feedback
- 🔴 Red mic icon = recording active
- 📨 Grayed send button = no message
- ⚠️  Red error text = validation failed
- ✅ Green checkmark = upload success

### Responsive Behavior
```
Desktop (≥768px):
┌────────────────────────────────────┐
│ Full width input bar                │
│ Multiple preview columns            │
│ Hover effects on buttons            │

Mobile (<768px):
┌──────────────┐
│ Full width   │
│ Stacked      │
│ Touch targets│
└──────────────┘
```

---

## 🎬 Visual Flow Diagram

```
                    START HERE
                        │
                        ▼
        ┌───────────────────────────┐
        │   AI Chat Opens           │
        │   (Text + Media ready)    │
        └───────────────────────────┘
                        │
             ┌──────────┼──────────┐
             │          │          │
             ▼          ▼          ▼
         [📎 Files] [📷 Camera] [🎤 Audio]
             │          │          │
         Picker     Device Cam   Recorder
             │          │          │
             ▼          ▼          ▼
        File List   Photo         Audio
         Preview    Preview       Preview
             │          │          │
             └──────────┴──────────┘
                        │
                        ▼
        ┌───────────────────────────┐
        │   User Adds Message       │
        │   (Optional)              │
        └───────────────────────────┘
                        │
                        ▼
        ┌───────────────────────────┐
        │   User Clicks [Send]      │
        └───────────────────────────┘
                        │
             ┌──────────┴──────────┐
             │                     │
    Text Only?         Has Files?
             │                     │
             ▼                     ▼
    streamChatMessage()  streamMultimodalChatMessage()
             │                     │
             │      Vision API (if images)
             │      PDF Extract (if PDFs)
             │      Context (if other files)
             │                     │
             └──────────┬──────────┘
                        │
                        ▼
        ┌───────────────────────────┐
        │   AI Response Streams     │
        │   Token by token          │
        └───────────────────────────┘
                        │
                        ▼
        ┌───────────────────────────┐
        │   Message Appears         │
        │   Formatted nicely        │
        │   With media displayed    │
        └───────────────────────────┘
                        │
                        ▼
                   Continue...
```

---

## 📦 What's in Each Preview

### Image Preview
```
┌──────────────────┐
│  📸 chart.png    │  
│                  │  ← Thumbnail with width/height
│  [Actual image]  │
│  ┌──────────────┐│
│  │              ││
│  │              ││
│  │              ││
│  └──────────────┘│
│  [X]   (remove)  │
└──────────────────┘
```

### Audio Preview
```
┌──────────────────────────────┐
│ 🎵 recording-123.webm        │
│ ┌──────────────────────────┐ │
│ │ [▶️] ▓▓▓▓▓░░░░░          │ │
│ │      00:15 / 00:45       │ │
│ └──────────────────────────┘ │
│ 145 KB    [⬇️ Download]       │
└──────────────────────────────┘
```

### Document Preview
```
┌──────────────────┐
│ 📄 report.pdf    │
│ ┌──────────────┐ │
│ │ PDF Icon     │ │
│ │ 2.5 MB       │ │
│ └──────────────┘ │
│ [X]   (remove)   │
└──────────────────┘
```

---

## 🌟 Highlights

✨ **Smooth Animations**
- Buttons scale on hover
- Progress bars animate smoothly
- Messages fade in
- Attachments slide in

🎯 **Clear Visual Hierarchy**
- Large buttons for main actions
- Subtle borders for secondary elements
- Color coding (red for remove, green for success)
- Icons + labels for clarity

📱 **Mobile First**
- Touch targets ≥40px
- Vertical layout on small screens
- Camera captures at device resolution
- Audio recording optimized for mobile

🎨 **Consistent Design**
- Matches Clarity's design system
- Gradient backgrounds
- Rounded corners
- Professional appearance

---

## 🔊 Audio Playback Details

```
┌─────────────────────────────────────┐
│  ▶️  file.webm        00:30 / 01:45  │
│  ╔═════════════════════════════════╗│
│  ║ ████████░░░░░░░░░░░░░░░░░░░░░║ │
│  ╚═════════════════════════════════╝│
│              [⬇️] Download          │
└─────────────────────────────────────┘

Features:
  • Play/pause toggle
  • Click bar to seek
  • Time display
  • Download button
  • Responsive to user input
  • Works in background
```

---

## ✅ Checklist for Users

When you see this interface, you can:
- ✅ Type and send text messages
- ✅ Upload files with one click
- ✅ Capture photos with camera
- ✅ Record voice messages
- ✅ Preview all attachments
- ✅ Remove unwanted files
- ✅ Play back audio
- ✅ Download voice messages
- ✅ See real-time progress
- ✅ Get helpful error messages

---

## 🚀 Ready to Use!

All features are live and ready. Simply:
1. Open the AI Chat page
2. Use the buttons as needed
3. Everything else works automatically!

No configuration needed. It just works! 🎉
