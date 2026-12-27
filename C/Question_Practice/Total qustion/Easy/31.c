#include <stdio.h>

int main()
{
    int a;
    printf("Ente your number : \n");
    scanf("%d", &a);
    if (a >= 18)
    {
        printf("Elegible for voting \n");
    }
    else
        printf("not Elegible for voting \n");

    return 0;
}