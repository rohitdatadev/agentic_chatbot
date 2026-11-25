import pytest
from app.services import pii_service
from app.services.pii_stream import StreamingDeanonymizer

def test_pii_detection_standard_entities():
    """Test that core PII identifiers (Email, Phone, Person, IP) are recognized in natural sentences."""
    text = "Please contact Rohit Sharma at rohit.sharma@domain.com, phone 9876543210 or server 10.0.0.1"
    filtered = pii_service.detect_pii(text)
    
    detected_types = {r.entity_type for r in filtered}
    assert "EMAIL_ADDRESS" in detected_types
    assert "PERSON" in detected_types
    assert "IP_ADDRESS" in detected_types
    assert "PHONE_NUMBER" in detected_types

def test_api_key_detection_and_masking():
    """Test that API keys (provider prefixes, Bearer tokens, assignments) are recognized cleanly."""
    sentences = [
        "Use the API key: sk_live_fFIpZf2W0hTsiR4MmSb9IbrX for authorization.",
        "Authorization: Bearer svc_test_9dK5jFhLbY1v8xPQ7rWnRkZgX3nF6Bt",
        "Participant uses AWS key AKIAUUI86FX0BRGXK51M in the production script.",
        "The api_key = 'bW7xLm8zK5n2R4jPfQvH9uT1eD6sXkYc' was used."
    ]
    for s in sentences:
        filtered = pii_service.detect_pii(s)
        api_key_results = [r for r in filtered if r.entity_type == "API_KEY"]
        assert len(api_key_results) >= 1, f"Failed to detect API_KEY in: {s}"

def test_fastino_gliner2_contextual_and_syntactic_safeguards():
    """Verify Fastino GLiNER2 catches contextual PII, URLs/IPv6, and rejects version/word FPs."""
    assert pii_service._gliner2_model is not None
    text = (
        "Customer CUST-984122 visited https://portal.example.com/profile from "
        "2001:0db8:85a3::8a2e:0370:7345 running app version 1.0.0 with swift delivery."
    )
    results = pii_service.detect_pii(text)
    detected = {(text[r.start:r.end], r.entity_type) for r in results}

    assert ("CUST-984122", "CUSTOMER_ID") in detected
    assert ("https://portal.example.com/profile", "URL") in detected
    assert ("2001:0db8:85a3::8a2e:0370:7345", "IP_ADDRESS") in detected
    assert all(span != "1.0.0" for span, _ in detected)
    assert all(span.lower() != "swift" for span, _ in detected)

def test_deanonymize_batch_replacement(sample_vault_mapping):
    """Test batch string replacement of multiple placeholders back into original values."""
    masked_text = "Hello <PERSON_1>, your code was sent to <EMAIL_ADDRESS_1> and server <IP_ADDRESS_1>."
    restored = pii_service.deanonymize_text(masked_text, sample_vault_mapping)
    
    assert "Rohit Sharma" in restored
    assert "rohit.sharma@example.com" in restored
    assert "192.168.1.100" in restored
    assert "<PERSON_1>" not in restored
    assert "<EMAIL_ADDRESS_1>" not in restored

def test_streaming_chunk_splitting_reconstruction(sample_vault_mapping):
    """
    FAILURE MODE: LLM streams tags split across SSE chunks (e.g. '<PER' + 'SON_1>').
    Verify that StreamingDeanonymizer buffers and reconstructs the split tags on the fly.
    """
    chunks = [
        "Hi ",
        "<PER",
        "SON_",
        "1>, I have ",
        "registered <EMAIL_",
        "ADDRESS_1>.",
        " All set!"
    ]
    
    deanon = StreamingDeanonymizer(sample_vault_mapping)
    output = []
    for c in chunks:
        emitted = deanon.process_chunk(c)
        if emitted:
            output.append(emitted)
    final = deanon.flush()
    if final:
        output.append(final)
        
    full_text = "".join(output)
    expected = "Hi Rohit Sharma, I have registered rohit.sharma@example.com. All set!"
    assert full_text == expected

def test_streaming_mathematical_operators_not_eaten(sample_vault_mapping):
    """
    FAILURE MODE: Code or math containing '<' or '>' without being a PII tag
    must not get eaten or indefinitely stalled in the buffer.
    """
    deanon = StreamingDeanonymizer(sample_vault_mapping)
    math_chunk = "if count < 10 and max_val > 50: return True"
    emitted = deanon.process_chunk(math_chunk) + deanon.flush()
    
    assert emitted == math_chunk

def test_streaming_buffer_safety_flush_on_dangling_bracket(sample_vault_mapping):
    """
    FAILURE MODE: A dangling '<' that is never closed must be flushed safely
    once max_placeholder_len is exceeded, preventing stream stalls.
    """
    deanon = StreamingDeanonymizer(sample_vault_mapping, max_placeholder_len=20)
    # 25 characters starting with '<' without any '>'
    chunk = "<this_is_a_very_long_unclosed_tag"
    emitted = deanon.process_chunk(chunk) + deanon.flush()
    
    assert emitted == chunk
