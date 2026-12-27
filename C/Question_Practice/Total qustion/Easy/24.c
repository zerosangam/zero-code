#include <stdio.h>

int main()
{
    int a;
    printf("Ente your number : \n");
    scanf("%d", &a);

    if (a < 0)
    {
        printf("The absolute value is : %d \n", a * (-1));
    }
    else
        printf("The absolute value is : %d \n", a);

    return 0;
}