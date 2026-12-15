Shader "MyWorld/Island Sky" {
    Properties {
        _Zenith ("Zenith", Color) = (.26,.50,.77,1)
        _Haze ("Distant haze", Color) = (.64,.74,.79,1)
        _SolarTint ("Warm sky toward sun", Color) = (.98,.88,.69,1)
    }
    SubShader {
        Tags { "Queue"="Background" "RenderType"="Background" "RenderPipeline"="UniversalPipeline" "PreviewType"="Skybox" }
        Cull Off ZWrite Off
        Pass {
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            CBUFFER_START(UnityPerMaterial)
                half4 _Zenith,_Haze,_SolarTint;
            CBUFFER_END
            struct Varyings { float4 position:SV_POSITION; float3 ray:TEXCOORD0; };
            Varyings Vert(float4 position:POSITION) {
                Varyings o;
                o.position=TransformObjectToHClip(position.xyz);
                o.ray=position.xyz;
                return o;
            }
            half4 Frag(Varyings i):SV_Target {
                float3 d=normalize(i.ray);
                float y=saturate(d.y);
                // The ocean is fogged into this same horizon colour; nothing
                // changes to a different sky ground colour beyond the far plane.
                half3 sky=lerp(_Haze.rgb,_Zenith.rgb,pow(y,.48));
                float a=saturate(dot(d,GetMainLight().direction));
                sky=lerp(sky,_SolarTint.rgb,.15*pow(a,9)*smoothstep(.0,.08,y));
                sky += .45*pow(a,520);
                return half4(sky,1);
            }
            ENDHLSL
        }
    }
}
