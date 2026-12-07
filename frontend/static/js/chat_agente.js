document.addEventListener("DOMContentLoaded",function(){
    const widget=document.getElementById("agent-chat-widget");
    if(!widget)return;
    const closeButton=document.getElementById("close-agent-chat");
    const minimizeButton=document.getElementById("minimize-agent-chat");
    const restoreButton=document.getElementById("restore-agent-chat");
    const form=document.getElementById("agent-chat-form");
    const input=document.getElementById("chat-message");
    const messages=document.getElementById("chat-messages");
    let historial=[];
    let enviando=false;
    // ESTADO INICIAL: CHAT CERRADO
    widget.classList.remove("is-minimized");
    widget.classList.add("is-closed");
    widget.setAttribute("aria-hidden","true");
    function openChat(){
        widget.classList.remove("is-closed","is-minimized");
        widget.setAttribute("aria-hidden","false");
        if(input)input.focus();
    }
    function closeChat(){
        widget.classList.add("is-closed");
        widget.classList.remove("is-minimized");
        widget.setAttribute("aria-hidden","true");
    }
    function minimizeChat(){
        widget.classList.remove("is-closed");
        widget.classList.add("is-minimized");
        widget.setAttribute("aria-hidden","false");
    }
    function mostrarMensaje(texto,tipo){
        const message=document.createElement("div");
        message.className=tipo==="user"?"user-message":"agent-message";
        const bubble=document.createElement("div");
        bubble.className="message-bubble";
        bubble.textContent=texto;
        message.appendChild(bubble);
        messages.appendChild(message);
        messages.scrollTop=messages.scrollHeight;
        return message;
    }
    document.addEventListener("click",function(event){
        const button=event.target.closest("#open-agent-chat");
        if(button){
            event.preventDefault();
            openChat();
        }
    });
    if(closeButton)closeButton.addEventListener("click",closeChat);
    if(minimizeButton)minimizeButton.addEventListener("click",minimizeChat);
    if(restoreButton)restoreButton.addEventListener("click",openChat);
    if(form&&input&&messages){
        form.addEventListener("submit",async function(event){
            event.preventDefault();
            const text=input.value.trim();
            if(!text||enviando)return;
            if(text.length>2000){
                mostrarMensaje("El mensaje no debe superar los 2000 caracteres.","agent");
                return;
            }
            enviando=true;
            input.disabled=true;
            const boton=form.querySelector('button[type="submit"]');
            if(boton)boton.disabled=true;
            mostrarMensaje(text,"user");
            input.value="";
            const indicador=mostrarMensaje("Escribiendo...","agent");
            try{
                const response=await fetch("/api/chat",{
                    method:"POST",
                    headers:{"Content-Type":"application/json"},
                    body:JSON.stringify({mensaje:text,historial:historial})
                });
                const data=await response.json();
                if(!response.ok)throw new Error(data.error||"Error al comunicarse con el agente.");
                const respuesta=data.respuesta;
                if(!respuesta)throw new Error("El agente no devolvió una respuesta.");
                indicador.remove();
                mostrarMensaje(respuesta,"agent");
                historial.push({role:"user",content:text});
                historial.push({role:"assistant",content:respuesta});
                historial=historial.slice(-20);
            }catch(error){
                indicador.remove();
                mostrarMensaje(error.message||"No se pudo conectar con el agente.","agent");
            }finally{
                enviando=false;
                input.disabled=false;
                if(boton)boton.disabled=false;
                input.focus();
                messages.scrollTop=messages.scrollHeight;
            }
        });
        input.addEventListener("keydown",function(event){
            if(event.key==="Enter"&&!event.shiftKey){
                event.preventDefault();
                form.requestSubmit();
            }
        });
    }
});