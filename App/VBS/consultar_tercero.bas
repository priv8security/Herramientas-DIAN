Attribute VB_Name = "ModuloTercerosDIAN"

Private Const DIAN_CARPETA_APP As String = "__DIAN_CARPETA_APP__"
Private Const xlAlinearDerecha As Long = -4152
Private Const xlAlinearIzquierda As Long = -4131

Private oCachePorNit As Object
Private Const TAMANO_LOTE_PRECARGA As Long = 40

' Ruta del script Python según la carpeta definida en .env al instalar la macro
Private Function RutaScriptConsulta() As String
    Dim oCarpeta As String

    oCarpeta = Trim$(DIAN_CARPETA_APP)
    If Len(oCarpeta) = 0 Then Exit Function
    If Right$(oCarpeta, 1) = "\" Or Right$(oCarpeta, 1) = "/" Then
        RutaScriptConsulta = oCarpeta & "ConsultaTerceros.py"
    Else
        RutaScriptConsulta = oCarpeta & "\ConsultaTerceros.py"
    End If
End Function

' Función para ejecutar ConsultaTerceros.py y capturar la salida
Private Function EjecutarPython(pArgumentos As String) As String
    Dim oShell As Object
    Dim oExec As Object
    Dim oComando As String
    Dim oSalida As String

    oComando = "pythonw """ & RutaScriptConsulta() & """ " & pArgumentos

    Set oShell = CreateObject("WScript.Shell")
    Set oExec = oShell.Exec(oComando)

    ' Sin DoEvents: si no, al arrastrar la fórmula otras UDF pisan el caché en medio de la consulta
    Do While oExec.Status = 0
    Loop

    oSalida = oExec.StdOut.ReadAll
    EjecutarPython = Trim(oSalida)
End Function

' Función para convertir la salida del script en DV (número) y razón social (texto)
Private Function ParsearSalidaTercero(pSalida As String) As Variant
    Dim oPartes() As String
    Dim oDv As Variant

    If Len(pSalida) = 0 Then
        ParsearSalidaTercero = Array(Empty, "")
        Exit Function
    End If

    oPartes = Split(pSalida, vbTab)
    If UBound(oPartes) < 1 Then
        ParsearSalidaTercero = Array(Empty, "")
        Exit Function
    End If

    If Len(Trim$(oPartes(0))) > 0 And IsNumeric(oPartes(0)) Then
        oDv = CDbl(Val(Trim$(oPartes(0))))
    Else
        oDv = Empty
    End If

    ParsearSalidaTercero = Array(oDv, Trim$(oPartes(1)))
End Function

' Función para dejar solo dígitos del NIT (sin dígito de verificación en la celda)
Private Function NitSoloNumeros(pNit As Variant) As String
    Dim oTexto As String
    Dim oIndice As Long
    Dim oCar As String

    oTexto = ""
    For oIndice = 1 To Len(CStr(pNit))
        oCar = Mid$(CStr(pNit), oIndice, 1)
        If oCar >= "0" And oCar <= "9" Then
            oTexto = oTexto & oCar
        End If
    Next oIndice

    NitSoloNumeros = oTexto
End Function

' Función para aplicar formato estándar a la celda del DV (color y alineación como el NIT)
Private Sub AplicarFormatoCeldaDv()
    On Error Resume Next
    Dim oCelda As Range

    If TypeName(Application.Caller) <> "Range" Then Exit Sub
    Set oCelda = Application.Caller
    If oCelda Is Nothing Then Exit Sub
    If oCelda.Cells.Count > 1 Then Exit Sub

    oCelda.Font.Color = vbBlack
    oCelda.Font.TintAndShade = 0

    If oCelda.Column > 1 Then
        If IsNumeric(oCelda.Offset(0, -1).Value2) Then
            oCelda.NumberFormat = oCelda.Offset(0, -1).NumberFormat
        Else
            oCelda.NumberFormat = "0"
        End If
    Else
        oCelda.NumberFormat = "0"
    End If

    oCelda.HorizontalAlignment = xlAlinearDerecha
End Sub

' Función para aplicar formato estándar a la celda de texto (razón social)
Private Sub AplicarFormatoCeldaTexto()
    On Error Resume Next
    Dim oCelda As Range

    If TypeName(Application.Caller) <> "Range" Then Exit Sub
    Set oCelda = Application.Caller
    If oCelda Is Nothing Then Exit Sub
    If oCelda.Cells.Count > 1 Then Exit Sub

    oCelda.Font.Color = vbBlack
    oCelda.Font.TintAndShade = 0
    oCelda.NumberFormat = "@"
    oCelda.HorizontalAlignment = xlAlinearIzquierda
End Sub

' Función para formatear DV y razón social cuando consultar_tercero desborda dos columnas
Private Sub AplicarFormatoDesbordeTercero()
    On Error Resume Next
    Dim oCelda As Range
    Dim oCeldaRazon As Range

    If TypeName(Application.Caller) <> "Range" Then Exit Sub
    Set oCelda = Application.Caller
    If oCelda Is Nothing Then Exit Sub
    If oCelda.Cells.Count > 1 Then Exit Sub

    Set oCeldaRazon = oCelda.Offset(0, 1)

    oCelda.Font.Color = vbBlack
    oCelda.Font.TintAndShade = 0
    If oCelda.Column > 1 And IsNumeric(oCelda.Offset(0, -1).Value2) Then
        oCelda.NumberFormat = oCelda.Offset(0, -1).NumberFormat
    Else
        oCelda.NumberFormat = "0"
    End If
    oCelda.HorizontalAlignment = xlAlinearDerecha

    oCeldaRazon.Font.Color = vbBlack
    oCeldaRazon.Font.TintAndShade = 0
    oCeldaRazon.NumberFormat = "@"
    oCeldaRazon.HorizontalAlignment = xlAlinearIzquierda
End Sub

' Registra una línea claveNIT + tab + DV + tab + razón en el caché de la sesión
Private Sub RegistrarLineaEnCache(ByVal pLinea As String)
    Dim oPartes() As String
    Dim oDv As Variant
    Dim oDiccionario As Object

    pLinea = Trim$(Replace(pLinea, vbCr, ""))
    If Len(pLinea) = 0 Then Exit Sub

    oPartes = Split(pLinea, vbTab)
    If UBound(oPartes) < 2 Then Exit Sub

    If Len(Trim$(oPartes(1))) > 0 And IsNumeric(oPartes(1)) Then
        oDv = CDbl(Val(Trim$(oPartes(1))))
    Else
        oDv = Empty
    End If

    Set oDiccionario = ObtenerCachePorNit()
    oDiccionario(Trim$(oPartes(0))) = Array(oDv, Trim$(oPartes(2)))
End Sub

' Carga el caché desde la salida de --lote (varias líneas TSV)
Private Sub CargarCacheDesdeSalidaLote(ByVal pSalida As String)
    Dim oLineas() As String
    Dim oIndice As Long

    If Len(pSalida) = 0 Then Exit Sub
    oLineas = Split(pSalida, vbLf)
    For oIndice = LBound(oLineas) To UBound(oLineas)
        RegistrarLineaEnCache oLineas(oIndice)
    Next oIndice
End Sub

' Función para obtener el diccionario de caché por NIT (persiste entre celdas recalculadas)
Private Function ObtenerCachePorNit() As Object
    If oCachePorNit Is Nothing Then
        Set oCachePorNit = CreateObject("Scripting.Dictionary")
    End If
    Set ObtenerCachePorNit = oCachePorNit
End Function

' Función para obtener DV y razón social (caché por NIT; sin estado global entre celdas)
Private Function ObtenerDatosTercero(ByVal pNit As String) As Variant
    Dim oSalida As String
    Dim oDatos As Variant
    Dim oDiccionario As Object

    If Len(pNit) = 0 Then
        ObtenerDatosTercero = Array(Empty, "")
        Exit Function
    End If

    Set oDiccionario = ObtenerCachePorNit()
    If oDiccionario.Exists(pNit) Then
        ObtenerDatosTercero = oDiccionario(pNit)
        Exit Function
    End If

    ' Un solo proceso: BD primero; DIAN solo si falta (más rápido que buscar + descargar)
    oSalida = EjecutarPython("--obtener " & pNit)

    oDatos = ParsearSalidaTercero(oSalida)
    If Not (IsEmpty(oDatos(0)) And Len(CStr(oDatos(1))) = 0) Then
        oDiccionario(pNit) = oDatos
    End If
    ObtenerDatosTercero = oDatos
End Function

' Quita un NIT del caché en memoria (para forzar lectura nueva)
Private Sub QuitarNitDeCache(ByVal pNit As String)
    If oCachePorNit Is Nothing Then Exit Sub
    If oCachePorNit.Exists(pNit) Then oCachePorNit.Remove pNit
End Sub

' Lee estado en BD: Array(estado, fecha, acción, DV, razón) — sin llamar a la DIAN
Private Function LeerEstadoBdTercero(ByVal pNit As String) As Variant
    Dim oSalida As String
    Dim oPartes() As String
    Dim oDv As Variant

    oSalida = EjecutarPython("--estado " & pNit)
    If Len(oSalida) = 0 Then
        LeerEstadoBdTercero = Array("no_en_bd", "", "consultar_dian", Empty, "")
        Exit Function
    End If

    oPartes = Split(oSalida, vbTab)
    If UBound(oPartes) < 2 Then
        LeerEstadoBdTercero = Array("no_en_bd", "", "consultar_dian", Empty, "")
        Exit Function
    End If

    If UBound(oPartes) >= 3 And Len(Trim$(oPartes(3))) > 0 And IsNumeric(oPartes(3)) Then
        oDv = CDbl(Val(Trim$(oPartes(3))))
    Else
        oDv = Empty
    End If

    If UBound(oPartes) >= 4 Then
        LeerEstadoBdTercero = Array(Trim$(oPartes(0)), Trim$(oPartes(1)), Trim$(oPartes(2)), oDv, Trim$(oPartes(4)))
    Else
        LeerEstadoBdTercero = Array(Trim$(oPartes(0)), Trim$(oPartes(1)), Trim$(oPartes(2)), oDv, "")
    End If
End Function

' Qué hacer con el registro en BD: ok_en_bd | reemplazar_desde_dian | revisar_o_forzar | consultar_dian
Public Function consultar_tercero_accion_bd(ByVal pNit As Variant) As String
    Dim oNit As String
    Dim oDatos As Variant

    oNit = NitSoloNumeros(pNit)
    oDatos = LeerEstadoBdTercero(oNit)
    consultar_tercero_accion_bd = CStr(oDatos(2))
End Function

' Resumen legible del registro en BD (estado, fecha, acción sugerida)
Public Function consultar_tercero_estado_bd(ByVal pNit As Variant) As String
    Dim oNit As String
    Dim oDatos As Variant

    oNit = NitSoloNumeros(pNit)
    oDatos = LeerEstadoBdTercero(oNit)
    consultar_tercero_estado_bd = CStr(oDatos(0)) & " | " & CStr(oDatos(1)) & " | " & CStr(oDatos(2))
End Function

' Reconsulta la DIAN, sobrescribe BD y caché; devuelve la razón social nueva
Public Function consultar_tercero_reemplazar(ByVal pNit As Variant) As String
    Dim oNit As String
    Dim oSalida As String
    Dim oDatos As Variant
    Dim oDiccionario As Object

    oNit = NitSoloNumeros(pNit)
    QuitarNitDeCache oNit
    oSalida = EjecutarPython("--forzar " & oNit)
    oDatos = ParsearSalidaTercero(oSalida)
    If Not (IsEmpty(oDatos(0)) And Len(CStr(oDatos(1))) = 0) Then
        Set oDiccionario = ObtenerCachePorNit()
        oDiccionario(oNit) = oDatos
    End If
    consultar_tercero_reemplazar = CStr(oDatos(1))
End Function

' Precarga muchos NIT en un solo Python (ejecutar antes de F9 en hojas grandes)
Public Sub precargar_terceros(Optional ByVal pRangoNits As Range)
    Dim oCelda As Range
    Dim oUnicos As Object
    Dim oClave As Variant
    Dim oNit As String
    Dim oLote As Collection
    Dim oIndice As Long
    Dim oArgumentos As String
    Dim oSalida As String
    Dim oPantalla As Boolean
    Dim oEventos As Boolean

    If pRangoNits Is Nothing Then
        If TypeName(Selection) <> "Range" Then Exit Sub
        Set pRangoNits = Selection
    End If

    Set oUnicos = CreateObject("Scripting.Dictionary")
    For Each oCelda In pRangoNits.Cells
        oNit = NitSoloNumeros(oCelda.Value2)
        If Len(oNit) > 0 Then
            If Not oUnicos.Exists(oNit) Then oUnicos.Add oNit, True
        End If
    Next oCelda

    Set oLote = New Collection
    oPantalla = Application.ScreenUpdating
    oEventos = Application.EnableEvents
    Application.ScreenUpdating = False
    Application.EnableEvents = False

    For Each oClave In oUnicos.Keys
        If ObtenerCachePorNit().Exists(oClave) Then GoTo SiguienteClave
        oLote.Add CStr(oClave)
        If oLote.Count >= TAMANO_LOTE_PRECARGA Then
            oArgumentos = "--lote "
            For oIndice = 1 To oLote.Count
                If oIndice > 1 Then oArgumentos = oArgumentos & ","
                oArgumentos = oArgumentos & oLote(oIndice)
            Next oIndice
            oSalida = EjecutarPython(oArgumentos)
            CargarCacheDesdeSalidaLote oSalida
            Set oLote = New Collection
        End If
SiguienteClave:
    Next oClave

    If oLote.Count > 0 Then
        oArgumentos = "--lote "
        For oIndice = 1 To oLote.Count
            If oIndice > 1 Then oArgumentos = oArgumentos & ","
            oArgumentos = oArgumentos & oLote(oIndice)
        Next oIndice
        oSalida = EjecutarPython(oArgumentos)
        CargarCacheDesdeSalidaLote oSalida
    End If

    Application.EnableEvents = oEventos
    Application.ScreenUpdating = oPantalla
    Application.CalculateFull
End Sub

' --- Fórmulas en la hoja (NIT en columna C, ej. C2) ---
' Flujo: caché en memoria → un Python por NIT (--obtener: BD y luego DIAN si hace falta).
' Calidad BD: consultar_tercero_accion_bd(C2) → ok_en_bd | reemplazar_desde_dian | revisar_o_forzar
' Si el nombre en BD está mal: consultar_tercero_reemplazar(C2) y recalcular DV/razón.
' Muchas filas: selecciona columna de NIT → Alt+F8 → precargar_terceros → luego F9.
' Para arrastrar hacia abajo, preferir dos columnas:
'   consultar_tercero_dv(C2)    | consultar_tercero_razon(C2)
' consultar_tercero(C2) desborda DV y razón a la derecha (una fila por fórmula).

' Función de hoja: solo dígito de verificación (número o #N/A si no hay DV)
Public Function consultar_tercero_dv(ByVal pNit As Variant) As Variant
    Dim oNit As String
    Dim oDatos As Variant
    Dim oDv As Variant

    oNit = NitSoloNumeros(pNit)
    oDatos = ObtenerDatosTercero(oNit)
    oDv = oDatos(0)

    If IsEmpty(oDv) Or Not IsNumeric(oDv) Then
        consultar_tercero_dv = CVErr(xlErrNA)
    Else
        consultar_tercero_dv = CDbl(oDv)
    End If

    AplicarFormatoCeldaDv
End Function

' Función de hoja: solo razón social
Public Function consultar_tercero_razon(ByVal pNit As Variant) As String
    Dim oNit As String
    Dim oDatos As Variant

    oNit = NitSoloNumeros(pNit)
    oDatos = ObtenerDatosTercero(oNit)
    consultar_tercero_razon = CStr(oDatos(1))
    AplicarFormatoCeldaTexto
End Function

' Función de hoja: DV (número) y razón social (desborde a la derecha)
Public Function consultar_tercero(ByVal pNit As Variant) As Variant
    Dim oNit As String
    Dim oDatos As Variant
    Dim oResultado(1 To 1, 1 To 2) As Variant
    Dim oDv As Variant

    oNit = NitSoloNumeros(pNit)
    oDatos = ObtenerDatosTercero(oNit)
    oDv = oDatos(0)

    If IsEmpty(oDv) Or Not IsNumeric(oDv) Then
        oResultado(1, 1) = CVErr(xlErrNA)
    Else
        oResultado(1, 1) = CDbl(oDv)
    End If
    oResultado(1, 2) = oDatos(1)

    consultar_tercero = oResultado
    AplicarFormatoDesbordeTercero
End Function