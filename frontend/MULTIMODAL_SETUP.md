# Multimodal Chat Setup Guide

Complete setup and deployment guide for the multimodal messaging features in Clarity AI Chat.

## Quick Start

The multimodal chat is fully integrated into the existing AIChat page. No additional setup is required beyond the standard Clarity installation.

### Key Components Added

1. **Type System** (`src/lib/multimodal-types.ts`)
   - Message and attachment types
   - File validation utilities
   - Media constants and helpers

2. **Hooks** (`src/lib/hooks/`)
   - `useFileUpload.ts` - File management
   - `useAudioRecorder.ts` - Audio recording

3. **UI Components** (`src/app/components/chat/`)
   - `AudioPlayer.tsx` - Playback controls
   - `AudioRecorder.tsx` - Recording interface
   - `MediaPreview.tsx` - Media display
   - `EnhancedMessageInput.tsx` - Input bar
   - `MultimodalMessage.tsx` - Message display

4. **API Integration** (`src/lib/api.ts`)
   - `sendMultimodalChatMessage()` - Upload endpoint
   - `streamMultimodalChatMessage()` - Streaming endpoint

5. **Main Component** (`src/app/pages/AIChat.tsx`)
   - Updated with multimodal support
   - Backward compatible with text-only messages

## Configuration

### Environment Variables

Add to `.env` (frontend):
```env
# API URL (if not localhost:8000)
VITE_API_URL=http://localhost:8000
```

Add to backend `.env`:
```env
# Vision API Provider (claude or gemini)
VISION_PROVIDER=claude
# or
VISION_PROVIDER=gemini

# Required API Keys (already in backend setup)
ANTHROPIC_API_KEY=your_anthropic_key
GOOGLE_API_KEY=your_google_key  # Only if using Gemini
```

### Backend Configuration

The backend already supports multimodal messages. Ensure your backend has:

1. **Claude or Gemini Vision API** enabled for image analysis
2. **PyMuPDF** for PDF text extraction:
   ```bash
   pip install pymupdf
   ```
3. **Upload endpoint** at `POST /chat/multimodal`

### Dependencies

All required dependencies are already in `package.json`:
- `react` - Core framework
- `lucide-react` - Icons
- `react-markdown` - Message rendering
- `remark-gfm` - Markdown enhancements

No additional npm packages needed!

## File Size Limits

Configure in `src/lib/multimodal-types.ts`:

```typescript
export const MAX_IMAGE_SIZE = 10 * 1024 * 1024;        // 10MB
export const MAX_AUDIO_SIZE = 30 * 1024 * 1024;        // 30MB
export const MAX_FILE_SIZE = 50 * 1024 * 1024;         // 50MB
export const MAX_ATTACHMENTS_PER_MESSAGE = 5;
```

Adjust based on your infrastructure and requirements.

## Supported File Types

**Images** (for vision analysis)
- `image/jpeg` - JPG files
- `image/png` - PNG files
- `image/gif` - GIF files
- `image/webp` - WebP files

**Audio** (for voice messages)
- `audio/webm` - WebM format
- `audio/mpeg` - MP3 files
- `audio/wav` - WAV files
- `audio/ogg` - OGG files

**Documents** (for context)
- `application/pdf` - PDF files
- `text/plain` - Text files
- `text/csv` - CSV files

Modify in `src/lib/multimodal-types.ts` to add/remove types.

## Styling Customization

All components use Tailwind CSS with the existing Clarity design system:

- **Colors**: Uses `primary`, `accent`, `foreground`, `muted-foreground`, `card`, `card-border`
- **Spacing**: Standard Tailwind spacing scale
- **Shadows**: Uses `shadow-lg` for emphasis
- **Borders**: Uses `border-primary/20` style for subtle borders
- **Gradients**: Matches Clarity's gradient aesthetic

Customize the existing Tailwind theme in `tailwind.config.js`.

### Key CSS Classes Reference

```css
/* Buttons */
.hover:scale-105 - Send button hover effect
.hover:border-primary/30 - Border highlight

/* Cards */
.bg-card - Card background
.border-card-border - Card border color
.backdrop-blur-xl - Frosted glass effect

/* States */
.opacity-50 - Disabled state
.disabled:cursor-not-allowed - Cursor feedback
.animate-pulse - Loading indicator
```

## Responsive Behavior

The chat is fully responsive:

**Mobile (< 768px)**
- Single column layout
- Touch-friendly button sizes (40px)
- Smaller text sizes (text-sm)
- Stacked preview grid

**Desktop (>= 768px)**
- Optimized spacing
- Larger text sizes (text-base)
- Multi-column preview grid
- Hover effects on buttons

Adjust breakpoints in Tailwind config if needed.

## Testing the Implementation

### Manual Testing Checklist

1. **Text Messages**
   - [ ] Send text message
   - [ ] Verify message appears and AI responds
   - [ ] Check markdown rendering in AI responses

2. **File Upload**
   - [ ] Upload PDF
   - [ ] Upload image
   - [ ] Upload CSV
   - [ ] Verify preview appears
   - [ ] Verify upload progress shows
   - [ ] Check file is sent with message

3. **Camera Capture**
   - [ ] Click camera button
   - [ ] Take photo
   - [ ] Verify image preview appears
   - [ ] Send message with photo
   - [ ] Verify AI analyzes photo

4. **Voice Recording**
   - [ ] Click microphone button
   - [ ] Grant microphone permission
   - [ ] Record audio message
   - [ ] Pause and resume
   - [ ] Stop recording
   - [ ] Verify audio preview appears
   - [ ] Play recorded audio
   - [ ] Send message with audio

5. **Error Handling**
   - [ ] Try uploading oversized file
   - [ ] Deny microphone permission
   - [ ] Send multiple attachments
   - [ ] Test with poor connection
   - [ ] Verify error messages display

### API Testing

```bash
# Test text message
curl -X POST http://localhost:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message":"Hello","user_id":"test"}'

# Test multimodal with file
curl -X POST http://localhost:8000/chat/multimodal \
  -F "message=Analyze this image" \
  -F "files=@image.jpg" \
  -F "user_id=test"
```

## Performance Optimization

### Image Optimization
- Images are auto-resized for thumbnails
- Blob URLs are generated for preview only
- Original quality preserved for upload

### Audio Optimization
- WebM codec provides good compression
- Echo cancellation reduces file size
- 16-bit mono recording recommended

### Network
- XHR progress tracking for uploads
- Streaming responses for faster UX
- Message history stored in localStorage

## Deployment

### Frontend Deployment
```bash
# Build production bundle
npm run build

# Output in dist/
# Deploy dist/ to your web server
```

The multimodal features work with all major hosting:
- Vercel, Netlify, GitHub Pages
- Docker containers
- Traditional servers
- CDN-hosted static assets

### Backend Requirements
Ensure backend is running with:
- `/chat/multimodal` endpoint enabled
- Vision API configured (Claude or Gemini)
- File upload handling
- Proper CORS headers

Example CORS setup:
```python
# backend/main.py
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure as needed
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

## Troubleshooting

### Issue: "Could not access microphone"
**Solution**: 
- Check browser permissions
- Use HTTPS (required for audio access)
- User must grant permission in browser

### Issue: "File type not supported"
**Solution**:
- Check `ALLOWED_TYPES` in `multimodal-types.ts`
- Verify file MIME type is correct
- Convert file to supported format

### Issue: "File too large"
**Solution**:
- Increase size limits in `multimodal-types.ts`
- Compress files before upload
- Check backend upload limits

### Issue: Images not analyzed
**Solution**:
- Verify Vision API key is set
- Check `VISION_PROVIDER` env variable
- Review backend logs for API errors

### Issue: Audio not playing
**Solution**:
- Verify browser supports WebM codec
- Check browser console for errors
- Try different browser

## Browser Support

| Feature | Chrome | Firefox | Safari | Edge |
|---------|--------|---------|--------|------|
| File Upload | ✅ | ✅ | ✅ | ✅ |
| Camera Capture | ✅ | ✅ | ✅ | ✅ |
| Audio Recording | ✅ | ✅ | 14.1+ | ✅ |
| WebM Codec | ✅ | ✅ | No | ✅ |
| File System | ✅ | ✅ | ✅ | ✅ |

*For Safari: May need MP3 encoding instead of WebM*

## Security Considerations

1. **File Validation**
   - Client-side type checking (user can override)
   - Server-side validation is required
   - Size limits enforced on both sides

2. **Permissions**
   - Microphone access requires user consent
   - Camera access requires user consent
   - Browser blocks audio by default

3. **Data Handling**
   - Files uploaded to backend for processing
   - Audio only stored temporarily during session
   - Images sent to Vision API (check provider privacy)

4. **HTTPS Required**
   - Audio recording requires secure context
   - Camera access requires secure context
   - Deploy on HTTPS in production

## Production Checklist

- [ ] Environment variables configured
- [ ] Backend `/chat/multimodal` endpoint tested
- [ ] Vision API key valid and working
- [ ] File size limits appropriate for infrastructure
- [ ] CORS headers properly configured
- [ ] HTTPS enabled (required for audio/camera)
- [ ] Error logging enabled
- [ ] Rate limiting applied to uploads
- [ ] Virus scanning configured (if applicable)
- [ ] User documentation updated
- [ ] Load testing completed
- [ ] Monitoring and alerts set up

## Support & Maintenance

### Regular Maintenance
- Monitor file upload logs
- Track Vision API usage and costs
- Review user-reported bugs
- Update dependencies quarterly

### Future Enhancements
See `MULTIMODAL_CHAT_README.md` for planned features.

## Questions?

Refer to:
1. `src/app/components/chat/MULTIMODAL_CHAT_README.md` - Feature documentation
2. Backend chat.py - API endpoint documentation
3. Component comments - Implementation details
