@echo off
REM QuickValidator v5 - Optimized for speed + accuracy on qwencritter25
REM Key changes from v4: removed {time_context}, removed priority chain, simplified output format

REM Test opossum set
C:\code\quickvalidator\ollama-batcher\bin\Debug\net10.0\ollama-batcher.exe --folder C:\code\training\opossum  --model qwencritter25 --prompt "You are identifying cats or opossums from home camera footage. Look for ONE of these clear signals: OPOSSUM = hairless rat-like tail (no fur, thick/pale), pointed white snout with pink nose, round black hairless ears, shaggy gray fur. CAT = furry fluffy tail, triangular fur-covered ears with visible earflaps, sleek/smooth fur, short flat face with colored nose. IMPORTANT: Do NOT continue evaluating after you see a clear signal. If the animal is too far to tell, return 'none'. There are no dogs. The white robot (bottom right) is not an animal. Output ONLY: comma-separated lowercase animal names or 'none'."

REM Test cat set
C:\code\quickvalidator\ollama-batcher\bin\Debug\net10.0\ollama-batcher.exe --folder C:\code\training\cat  --model qwencritter25 --prompt "You are identifying cats or opossums from home camera footage. Look for ONE of these clear signals: OPOSSUM = hairless rat-like tail (no fur, thick/pale), pointed white snout with pink nose, round black hairless ears, shaggy gray fur. CAT = furry fluffy tail, triangular fur-covered ears with visible earflaps, sleek/smooth fur, short flat face with colored nose. IMPORTANT: Do NOT continue evaluating after you see a clear signal. If the animal is too far to tell, return 'none'. There are no dogs. The white robot (bottom right) is not an animal. Output ONLY: comma-separated lowercase animal names or 'none'."
