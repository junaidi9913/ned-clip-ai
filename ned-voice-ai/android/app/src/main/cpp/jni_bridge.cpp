#include <jni.h>
#include <mutex>
#include <string>

extern "C" {
void* ptt_create(const char*, const char*, const char*, const char*, float, float, int, int, int, int);
double ptt_warmup(void*);
void ptt_destroy(void*);
void* ptt_stream_start(void*, const char*, const char*);
int ptt_stream_read(void*, float**, int*);
void ptt_stream_cancel(void*);
void ptt_stream_end(void*);
void ptt_free_audio(float*);
}

struct NedEngine {
    void* tts = nullptr;
    void* active_stream = nullptr;
    std::mutex stream_mutex;
    std::mutex synthesis_mutex;
};

static NedEngine* engine_from(jlong value) {
    return reinterpret_cast<NedEngine*>(value);
}

extern "C" JNIEXPORT jlong JNICALL
Java_ai_ned_voice_NativePocketTts_nativeCreate(
        JNIEnv* env, jobject, jstring models, jstring voices, jstring tokenizer,
        jstring precision, jfloat temperature, jfloat eos_threshold, jint lsd_steps, jint threads,
        jint sentence_pause_ms, jint max_text_tokens) {
    if (!models || !voices || !tokenizer || !precision) return 0;
    const char* model_path = env->GetStringUTFChars(models, nullptr);
    if (!model_path) return 0;
    const char* voice_path = env->GetStringUTFChars(voices, nullptr);
    if (!voice_path) { env->ReleaseStringUTFChars(models, model_path); return 0; }
    const char* tokenizer_path = env->GetStringUTFChars(tokenizer, nullptr);
    if (!tokenizer_path) {
        env->ReleaseStringUTFChars(voices, voice_path);
        env->ReleaseStringUTFChars(models, model_path);
        return 0;
    }
    const char* precision_value = env->GetStringUTFChars(precision, nullptr);
    if (!precision_value) {
        env->ReleaseStringUTFChars(tokenizer, tokenizer_path);
        env->ReleaseStringUTFChars(voices, voice_path);
        env->ReleaseStringUTFChars(models, model_path);
        return 0;
    }

    auto* engine = new NedEngine();
    engine->tts = ptt_create(model_path, voice_path, tokenizer_path, precision_value,
                             temperature, eos_threshold, lsd_steps, threads, sentence_pause_ms,
                             max_text_tokens);

    env->ReleaseStringUTFChars(models, model_path);
    env->ReleaseStringUTFChars(voices, voice_path);
    env->ReleaseStringUTFChars(tokenizer, tokenizer_path);
    env->ReleaseStringUTFChars(precision, precision_value);
    if (!engine->tts) { delete engine; return 0; }
    return reinterpret_cast<jlong>(engine);
}

extern "C" JNIEXPORT jdouble JNICALL
Java_ai_ned_voice_NativePocketTts_nativeWarmup(JNIEnv*, jobject, jlong value) {
    auto* engine = engine_from(value);
    return (engine && engine->tts) ? ptt_warmup(engine->tts) : -1.0;
}

extern "C" JNIEXPORT jboolean JNICALL
Java_ai_ned_voice_NativePocketTts_nativeSynthesize(
        JNIEnv* env, jobject, jlong value, jstring text, jstring voice, jobject sink) {
    auto* engine = engine_from(value);
    if (!engine || !engine->tts || !text || !voice || !sink) return JNI_FALSE;
    std::lock_guard<std::mutex> guard(engine->synthesis_mutex);
    const char* text_utf8 = env->GetStringUTFChars(text, nullptr);
    if (!text_utf8) return JNI_FALSE;
    const char* voice_utf8 = env->GetStringUTFChars(voice, nullptr);
    if (!voice_utf8) {
        env->ReleaseStringUTFChars(text, text_utf8);
        return JNI_FALSE;
    }
    void* stream = ptt_stream_start(engine->tts, text_utf8, voice_utf8);
    env->ReleaseStringUTFChars(text, text_utf8);
    env->ReleaseStringUTFChars(voice, voice_utf8);
    if (!stream) return JNI_FALSE;

    {
        std::lock_guard<std::mutex> stream_guard(engine->stream_mutex);
        engine->active_stream = stream;
    }
    jclass sink_class = env->GetObjectClass(sink);
    jmethodID on_audio = sink_class ? env->GetMethodID(sink_class, "onAudio", "([F)Z") : nullptr;
    bool success = on_audio != nullptr && !env->ExceptionCheck();
    while (success) {
        float* samples = nullptr;
        int count = 0;
        const int state = ptt_stream_read(stream, &samples, &count);
        if (state == 0) break;
        if (state < 0) { success = false; break; }
        if (count <= 0) { ptt_free_audio(samples); success = false; break; }
        jfloatArray chunk = env->NewFloatArray(count);
        if (!chunk) { ptt_free_audio(samples); success = false; break; }
        env->SetFloatArrayRegion(chunk, 0, count, samples);
        ptt_free_audio(samples);
        if (env->ExceptionCheck()) {
            env->DeleteLocalRef(chunk);
            env->ExceptionClear();
            success = false;
            break;
        }
        const jboolean accepted = env->CallBooleanMethod(sink, on_audio, chunk);
        env->DeleteLocalRef(chunk);
        if (env->ExceptionCheck()) { env->ExceptionClear(); success = false; break; }
        if (!accepted) { success = false; break; }
    }
    {
        std::lock_guard<std::mutex> stream_guard(engine->stream_mutex);
        engine->active_stream = nullptr;
    }
    ptt_stream_end(stream);
    if (sink_class) env->DeleteLocalRef(sink_class);
    return success ? JNI_TRUE : JNI_FALSE;
}

extern "C" JNIEXPORT void JNICALL
Java_ai_ned_voice_NativePocketTts_nativeStop(JNIEnv*, jobject, jlong value) {
    auto* engine = engine_from(value);
    if (engine) {
        std::lock_guard<std::mutex> stream_guard(engine->stream_mutex);
        if (engine->active_stream) ptt_stream_cancel(engine->active_stream);
    }
}

extern "C" JNIEXPORT void JNICALL
Java_ai_ned_voice_NativePocketTts_nativeDestroy(JNIEnv*, jobject, jlong value) {
    auto* engine = engine_from(value);
    if (!engine) return;
    {
        std::lock_guard<std::mutex> stream_guard(engine->stream_mutex);
        if (engine->active_stream) ptt_stream_cancel(engine->active_stream);
    }
    std::lock_guard<std::mutex> guard(engine->synthesis_mutex);
    ptt_destroy(engine->tts);
    delete engine;
}
