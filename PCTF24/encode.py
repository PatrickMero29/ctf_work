import base64
'''
# Provided cipher text
cipher_text = 'QRVWUFdWEUpdXEVGCF8DVEoYEEIBBlEAE0dQAURFD1I='
srt_key = 'secretkey'

# Base64 decode
encoded_val = base64.b64decode(cipher_text).decode()
print(encoded_val)

# Initialize variables for decrypted output
half_len = len(encoded_val) // 2
decrypted_output = []

# Perform XOR decryption (reverse the encryption process)
for i in range(half_len):
    enc_p1 = encoded_val[i]
    enc_p2 = encoded_val[half_len + i]
    
    c1 = ord(enc_p1) ^ ord(srt_key[i % len(srt_key)])
    c2 = ord(enc_p2) ^ ord(srt_key[i % len(srt_key)])
    
    decrypted_output.append(chr(c1))
    decrypted_output.append(chr(c2))

# Reverse the second half to reconstruct the original input
half = len(decrypted_output) // 2
print(decrypted_output)
d_output = ''.join(decrypted_output)
print("d=", d_output)
print(decrypted_output[:half])
print(decrypted_output[half:])
print(decrypted_output[half:][::-1])
print(decrypted_output[:half] + decrypted_output[half:][::-1])

original_input = ''.join(decrypted_output[:half] + decrypted_output[half:][::-1])

# Output the flag in the format pctf{...}
print(original_input)
'''

# Provided cipher text and secret key
cipher_text = 'QRVWUFdWEUpdXEVGCF8DVEoYEEIBBlEAE0dQAURFD1I='
srt_key = 'secretkey'

# Decode the base64 encoded cipher text
encoded_val = base64.b64decode(cipher_text).decode()

# Length of the decoded value should be even
half_len = len(encoded_val) // 2
first_half = encoded_val[:half_len]
second_half = encoded_val[half_len:]

# Decrypt using XOR operation and the secret key
decrypted_first_half = []
decrypted_second_half = []

for i in range(half_len):
    # XOR the first half with the secret key
    c1 = ord(first_half[i]) ^ ord(srt_key[i % len(srt_key)])
    # XOR the second half with the secret key (since this was reversed during encryption)
    c2 = ord(second_half[i]) ^ ord(srt_key[i % len(srt_key)])
    
    decrypted_first_half.append(chr(c1))
    decrypted_second_half.append(chr(c2))

# Reassemble the original input by reversing the second half
decrypted_output = ''.join(decrypted_first_half + decrypted_second_half[::-1])

# The input should now be the original plaintext, wrapped in the flag format
print(f"pctf{{{decrypted_output}}}")

